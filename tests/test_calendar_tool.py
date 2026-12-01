import unittest
from unittest.mock import Mock, patch

from app.tools.google_calendar import criar_evento


TELEGRAM_OK = (
    "Mensagem enviada com sucesso pelo Telegram! ID da mensagem: 123"
)


def service_with_events():
    service = Mock()
    events_service = service.events.return_value
    events_service.list.return_value.execute.return_value = {"items": []}
    events_service.insert.return_value.execute.return_value = {
        "summary": "Reunião de avaliação",
        "id": "event-123",
        "htmlLink": "https://calendar.example/event-123",
        "start": {"dateTime": "2099-12-01T14:00:00-03:00"},
    }
    return service, events_service


class CalendarToolTests(unittest.TestCase):
    def test_calendar_creation_and_telegram_success_are_both_reported(self):
        service, events = service_with_events()
        with patch(
            "app.tools.google_calendar.get_calendar_service",
            return_value=service,
        ), patch(
            "app.tools.google_calendar.enviar_mensagem_telegram",
            return_value=TELEGRAM_OK,
        ) as send:
            result = criar_evento(
                "Reunião de avaliação",
                "2099-12-01 14:00",
                "2099-12-01 15:00",
                "Avaliar jogador selecionado.",
            )

        self.assertIn("Reunião criada com sucesso!", result)
        self.assertIn("Notificação Telegram confirmada", result)
        events.insert.assert_called_once()
        send.assert_called_once()

    def test_telegram_failure_is_not_reported_as_notification_success(self):
        service, events = service_with_events()
        with patch(
            "app.tools.google_calendar.get_calendar_service",
            return_value=service,
        ), patch(
            "app.tools.google_calendar.enviar_mensagem_telegram",
            return_value="Erro: token do Telegram não configurado.",
        ):
            result = criar_evento(
                "Reunião de avaliação",
                "2099-12-01 14:00",
                "2099-12-01 15:00",
            )

        self.assertIn("Reunião criada com sucesso!", result)
        self.assertIn("notificação Telegram não foi confirmada", result)
        self.assertNotIn("Notificação Telegram confirmada", result)
        events.insert.assert_called_once()

    def test_calendar_conflict_prevents_event_and_telegram(self):
        service, events = service_with_events()
        events.list.return_value.execute.return_value = {
            "items": [{"summary": "Evento existente", "status": "confirmed"}]
        }
        with patch(
            "app.tools.google_calendar.get_calendar_service",
            return_value=service,
        ), patch(
            "app.tools.google_calendar.enviar_mensagem_telegram"
        ) as send:
            result = criar_evento(
                "Reunião de avaliação",
                "2099-12-01 14:00",
                "2099-12-01 15:00",
            )

        self.assertIn("Não criei a reunião", result)
        events.insert.assert_not_called()
        send.assert_not_called()

    def test_past_meeting_is_rejected_before_calendar_access(self):
        with patch(
            "app.tools.google_calendar.get_calendar_service"
        ) as get_service, patch(
            "app.tools.google_calendar.enviar_mensagem_telegram"
        ) as send:
            result = criar_evento(
                "Reunião de avaliação",
                "2000-01-01 14:00",
                "2000-01-01 15:00",
            )

        self.assertIn("data futura", result)
        get_service.assert_not_called()
        send.assert_not_called()

    def test_calendar_response_without_event_id_is_not_confirmed(self):
        service, events = service_with_events()
        events.insert.return_value.execute.return_value = {
            "summary": "Reunião de avaliação"
        }
        with patch(
            "app.tools.google_calendar.get_calendar_service",
            return_value=service,
        ), patch(
            "app.tools.google_calendar.enviar_mensagem_telegram"
        ) as send:
            result = criar_evento(
                "Reunião de avaliação",
                "2099-12-01 14:00",
                "2099-12-01 15:00",
            )

        self.assertIn("não confirmou o ID do evento", result)
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
