"""Recuperação OAuth com arquivos temporários e serviços simulados."""

import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from google.auth.exceptions import RefreshError

from app.tools import google_calendar


class CalendarAuthTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        self.token_file = directory / "token.json"
        self.credentials_file = directory / "credentials.json"
        self.old_token = '{"token": "token-antigo-simulado"}'
        self.token_file.write_text(self.old_token, encoding="utf-8")
        self.credentials_file.write_text("{}", encoding="utf-8")

        self.credentials = Mock()
        self.credentials.valid = False
        self.credentials.expired = True
        self.credentials.refresh_token = "refresh-simulado"
        self.credentials.to_json.return_value = '{"token": "token-renovado-simulado"}'
        self.new_credentials = Mock()
        self.new_credentials.valid = True
        self.new_credentials.to_json.return_value = '{"token": "token-novo-simulado"}'
        self.flow = Mock()
        self.flow.run_local_server.return_value = self.new_credentials
        self.service = Mock()

        patches = {
            "token": patch.object(google_calendar, "TOKEN_FILE", self.token_file),
            "credentials_file": patch.object(
                google_calendar, "CREDENTIALS_FILE", self.credentials_file,
            ),
            "load": patch.object(
                google_calendar.Credentials, "from_authorized_user_file",
                return_value=self.credentials,
            ),
            "create_flow": patch.object(
                google_calendar.InstalledAppFlow, "from_client_secrets_file",
                return_value=self.flow,
            ),
            "request": patch.object(google_calendar, "Request"),
            "build": patch.object(google_calendar, "build", return_value=self.service),
            "print": patch("builtins.print"),
            "network": patch.object(
                socket.socket, "connect",
                side_effect=AssertionError("Rede bloqueada nos testes"),
            ),
        }
        self.mocks = {}
        for name, patcher in patches.items():
            self.mocks[name] = patcher.start()
            self.addCleanup(patcher.stop)

    def assert_old_token_preserved(self):
        self.assertEqual(self.token_file.read_text(encoding="utf-8"), self.old_token)

    def test_valid_token_uses_existing_authorization_without_refresh_or_consent(self):
        self.credentials.valid = True
        self.credentials.expired = False

        result = google_calendar.get_calendar_service()

        self.assertIs(result, self.service)
        self.mocks["load"].assert_called_once_with(
            str(self.token_file), google_calendar.SCOPES,
        )
        self.credentials.refresh.assert_not_called()
        self.mocks["create_flow"].assert_not_called()
        self.mocks["request"].assert_not_called()
        self.mocks["build"].assert_called_once_with(
            "calendar", "v3", credentials=self.credentials,
        )
        self.assert_old_token_preserved()

    def test_successful_refresh_saves_renewed_token_without_browser_consent(self):
        def refreshed(_request):
            self.credentials.valid = True
            self.credentials.expired = False

        self.credentials.refresh.side_effect = refreshed

        result = google_calendar.get_calendar_service()

        self.assertIs(result, self.service)
        self.credentials.refresh.assert_called_once_with(self.mocks["request"].return_value)
        self.mocks["create_flow"].assert_not_called()
        self.assertEqual(
            self.token_file.read_text(encoding="utf-8"),
            self.credentials.to_json.return_value,
        )
        self.mocks["build"].assert_called_once_with(
            "calendar", "v3", credentials=self.credentials,
        )

    def test_invalid_grant_gets_consent_once_and_saves_only_after_success(self):
        self.credentials.refresh.side_effect = RefreshError(
            "invalid_grant: Token has been expired or revoked.",
            {"error": "invalid_grant", "error_description": "Token has been expired or revoked."},
        )

        def consent(**_kwargs):
            self.assert_old_token_preserved()
            self.mocks["build"].assert_not_called()
            return self.new_credentials

        self.flow.run_local_server.side_effect = consent

        result = google_calendar.get_calendar_service()

        self.assertIs(result, self.service)
        self.credentials.refresh.assert_called_once_with(self.mocks["request"].return_value)
        self.mocks["create_flow"].assert_called_once_with(
            str(self.credentials_file), google_calendar.SCOPES,
        )
        self.flow.run_local_server.assert_called_once_with(port=0, prompt="consent")
        self.assertEqual(
            self.token_file.read_text(encoding="utf-8"),
            self.new_credentials.to_json.return_value,
        )
        self.credentials.to_json.assert_not_called()
        self.mocks["build"].assert_called_once_with(
            "calendar", "v3", credentials=self.new_credentials,
        )

    def test_other_refresh_error_preserves_file_and_does_not_start_consent(self):
        error = RefreshError(
            "Temporarily unavailable", {"error": "temporarily_unavailable"},
        )
        self.credentials.refresh.side_effect = error

        with self.assertRaises(RefreshError) as raised:
            google_calendar.get_calendar_service()

        self.assertIs(raised.exception, error)
        self.credentials.refresh.assert_called_once()
        self.mocks["create_flow"].assert_not_called()
        self.flow.run_local_server.assert_not_called()
        self.mocks["build"].assert_not_called()
        self.assert_old_token_preserved()

    def test_cancelled_consent_preserves_token_and_does_not_build_calendar_service(self):
        self.credentials.refresh.side_effect = RefreshError(
            "Invalid grant", {"error": "invalid_grant"},
        )
        self.flow.run_local_server.side_effect = RuntimeError("Consentimento cancelado no teste")

        with self.assertRaisesRegex(RuntimeError, "Consentimento cancelado"):
            google_calendar.get_calendar_service()

        self.flow.run_local_server.assert_called_once_with(port=0, prompt="consent")
        self.mocks["build"].assert_not_called()
        self.credentials.to_json.assert_not_called()
        self.new_credentials.to_json.assert_not_called()
        self.assert_old_token_preserved()


if __name__ == "__main__":
    unittest.main()
