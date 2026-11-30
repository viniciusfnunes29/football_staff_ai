import unittest
from unittest.mock import Mock, patch

from app.tools.google_calendar import listar_eventos


class ListarEventosTests(unittest.TestCase):
    def test_lista_eventos_sem_acessar_google(self):
        service = Mock()
        service.events.return_value.list.return_value.execute.return_value = {
            "items": [
                {
                    "id": "evento-1",
                    "summary": "Reuniao tecnica",
                    "start": {"dateTime": "2026-12-01T10:30:00-03:00"},
                }
            ]
        }

        with patch(
            "app.tools.google_calendar.get_calendar_service",
            return_value=service,
        ):
            resultado = listar_eventos(
                "2026-12-01 09:00",
                "2026-12-01 12:00",
            )

        self.assertIn("Reuniao tecnica", resultado)
        self.assertIn("2026-12-01 10:30", resultado)
        self.assertIn("evento-1", resultado)

    def test_intervalo_invalido_nao_tenta_autenticar(self):
        with patch(
            "app.tools.google_calendar.get_calendar_service"
        ) as get_calendar_service:
            resultado = listar_eventos(
                "2026-12-01 12:00",
                "2026-12-01 09:00",
            )

        self.assertEqual(
            resultado,
            "Erro: a data final precisa ser posterior à inicial.",
        )
        get_calendar_service.assert_not_called()


if __name__ == "__main__":
    unittest.main()
