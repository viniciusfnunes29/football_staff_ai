import unittest
from unittest.mock import Mock, patch

from app.tools.telegram import enviar_mensagem_telegram


class TelegramTests(unittest.TestCase):
    def setUp(self):
        self.token_patch = patch("app.tools.telegram.TOKEN", "test-token")
        self.chat_patch = patch("app.tools.telegram.CHAT_ID", "test-chat")
        self.token_patch.start()
        self.chat_patch.start()
        self.addCleanup(self.token_patch.stop)
        self.addCleanup(self.chat_patch.stop)

    def test_success_requires_api_confirmation_and_message_id(self):
        response = Mock()
        response.json.return_value = {
            "ok": True,
            "result": {"message_id": 42},
        }

        with patch("app.tools.telegram.requests.post", return_value=response):
            resultado = enviar_mensagem_telegram("Teste controlado")

        self.assertIn("Mensagem enviada com sucesso", resultado)
        self.assertIn("ID da mensagem: 42", resultado)
        response.raise_for_status.assert_called_once()

    def test_api_error_is_not_reported_as_success(self):
        response = Mock()
        response.json.return_value = {
            "ok": False,
            "description": "Chat not found",
        }

        with patch("app.tools.telegram.requests.post", return_value=response):
            resultado = enviar_mensagem_telegram("Teste controlado")

        self.assertTrue(resultado.startswith("Erro"))
        self.assertNotIn("sucesso", resultado)

    def test_success_without_message_id_is_not_confirmed(self):
        response = Mock()
        response.json.return_value = {"ok": True, "result": {}}

        with patch("app.tools.telegram.requests.post", return_value=response):
            resultado = enviar_mensagem_telegram("Teste controlado")

        self.assertTrue(resultado.startswith("Erro"))

    def test_missing_configuration_does_not_make_request(self):
        with patch("app.tools.telegram.TOKEN", None), patch(
            "app.tools.telegram.requests.post"
        ) as post:
            resultado = enviar_mensagem_telegram("Teste controlado")

        self.assertTrue(resultado.startswith("Erro"))
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
