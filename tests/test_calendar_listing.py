"""Consulta de agenda com serviço simulado, sem escrita nem mensagens."""

import socket
import unittest
from unittest.mock import Mock, patch

from googleapiclient.errors import HttpError
from httplib2 import Response

from app.tools.google_calendar import listar_eventos


class CalendarListingTests(unittest.TestCase):
    def setUp(self):
        self.service = Mock()
        self.events = self.service.events.return_value
        self.events.list.return_value.execute.return_value = {"items": []}
        service_patch = patch(
            "app.tools.google_calendar.get_calendar_service", return_value=self.service,
        )
        self.get_service = service_patch.start()
        self.addCleanup(service_patch.stop)
        send_patch = patch("app.tools.google_calendar.enviar_mensagem_telegram")
        self.send = send_patch.start()
        self.addCleanup(send_patch.stop)
        network_patch = patch.object(
            socket.socket, "connect", side_effect=AssertionError("Rede bloqueada nos testes"),
        )
        network_patch.start()
        self.addCleanup(network_patch.stop)

    def assert_read_only(self):
        for operation in ("insert", "patch", "update", "delete", "move", "import_"):
            getattr(self.events, operation).assert_not_called()
        self.send.assert_not_called()

    def test_exact_interval_is_sent_and_shown_without_writing(self):
        self.events.list.return_value.execute.return_value = {"items": [{
            "id": "ocupado", "summary": "Reunião existente", "status": "confirmed",
            "start": {"dateTime": "2026-12-10T14:10:00-03:00"},
        }]}

        result = listar_eventos("2026-12-10 14:00", "2026-12-10 14:30")

        self.events.list.assert_called_once_with(
            calendarId="primary",
            timeMin="2026-12-10T14:00:00-03:00",
            timeMax="2026-12-10T14:30:00-03:00",
            maxResults=50, singleEvents=True, orderBy="startTime",
        )
        self.assertIn("2026-12-10 14:00 até 2026-12-10 14:30", result)
        self.assertIn("Fuso: America/Bahia", result)
        self.assertIn("ID: ocupado | bloqueia o horário", result)
        self.assert_read_only()

    def test_empty_result_keeps_the_query_interval(self):
        result = listar_eventos("2026-12-10T17:00:00Z", "2026-12-10T17:30:00Z")

        self.assertIn("2026-12-10 14:00 até 2026-12-10 14:30", result)
        self.assertIn("Fuso: America/Bahia", result)
        self.assertIn("Nenhum compromisso encontrado nesse período.", result)
        self.assertNotIn("Reunião criada", result)
        self.assert_read_only()

    def test_invalid_dates_do_not_access_calendar(self):
        for inicio, fim in (
            ("data inválida", "2026-12-10 14:30"),
            ("2026-12-10 14:30", "2026-12-10 14:00"),
        ):
            with self.subTest(inicio=inicio, fim=fim):
                result = listar_eventos(inicio, fim)
                self.assertTrue(result.startswith("Erro:"))
        self.get_service.assert_not_called()
        self.assert_read_only()

    def test_missing_credentials_is_an_error_not_an_empty_calendar(self):
        self.get_service.side_effect = FileNotFoundError("Arquivo credentials.json não encontrado.")

        result = listar_eventos("2026-12-10 14:00", "2026-12-10 14:30")

        self.assertTrue(result.startswith("Erro:"))
        self.assertIn("credentials.json", result)
        self.assertNotIn("Nenhum compromisso", result)
        self.events.list.assert_not_called()
        self.assert_read_only()

    def test_http_error_exposes_status_without_url_or_body(self):
        self.events.list.return_value.execute.side_effect = HttpError(
            Response({"status": "403"}),
            b'{"error":{"message":"detalhe privado de teste"}}',
            uri="https://calendar.example/events?access_token=segredo-de-teste",
        )

        result = listar_eventos("2026-12-10 14:00", "2026-12-10 14:30")

        self.assertEqual(result, "Erro na consulta ao Google Calendar: HTTP 403.")
        self.assertNotIn("segredo", result)
        self.assertNotIn("calendar.example", result)
        self.assertNotIn("detalhe privado", result)
        self.assertNotIn("Nenhum compromisso", result)
        self.assert_read_only()

    def test_cancelled_and_transparent_events_are_not_labeled_busy(self):
        self.events.list.return_value.execute.return_value = {"items": [
            {"id": "cancelado", "summary": "Cancelado", "status": "cancelled"},
            {"id": "informativo", "summary": "Lembrete", "transparency": "transparent"},
            {"id": "ocupado", "summary": "Reunião", "status": "confirmed"},
        ]}

        result = listar_eventos("2026-12-10 14:00", "2026-12-10 14:30")

        self.assertIn("ID: cancelado | cancelado; não bloqueia o horário", result)
        self.assertIn("ID: informativo | transparente; não bloqueia o horário", result)
        self.assertIn("ID: ocupado | bloqueia o horário", result)
        self.assert_read_only()


if __name__ == "__main__":
    unittest.main()
