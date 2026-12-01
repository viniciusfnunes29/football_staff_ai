import contextlib
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.main import executar_demonstracao


class DemonstrationTests(unittest.TestCase):
    def test_confirmed_flow_schedules_meeting_after_analyst_selection(self):
        result = SimpleNamespace(
            relatorio="Relatório preliminar",
            candidato_selecionado="Jogador B",
            posicao_alvo="atacante",
        )
        events = []

        def prepare(user_id, session_id, posicao_alvo):
            events.append("scout-analyst")
            self.assertEqual(user_id, "staff_bahia")
            self.assertEqual(session_id, "football-staff-demonstracao-v2")
            self.assertEqual(posicao_alvo, "atacante")
            return result

        def schedule(flow_result, start, duracao_minutos):
            events.append("secretary-calendar-telegram")
            self.assertIs(flow_result, result)
            self.assertEqual(start, "2099-12-01 14:00")
            self.assertEqual(duracao_minutos, 60)
            return "Reunião criada com sucesso! Notificação Telegram confirmada."

        output = io.StringIO()
        with patch(
            "builtins.input",
            side_effect=["atacante", "2099-12-01 14:00", "", "s"],
        ), patch(
            "app.main.executar_fluxo_demonstracao",
            side_effect=prepare,
        ), patch(
            "app.main.agendar_reuniao_da_demonstracao",
            side_effect=schedule,
        ), contextlib.redirect_stdout(output):
            executar_demonstracao()

        self.assertEqual(events, ["scout-analyst", "secretary-calendar-telegram"])
        self.assertIn("Jogador B", output.getvalue())
        self.assertIn("Notificação Telegram confirmada", output.getvalue())

    def test_cancelled_confirmation_does_not_create_event(self):
        result = SimpleNamespace(
            relatorio="Relatório preliminar",
            candidato_selecionado="Jogador B",
            posicao_alvo="atacante",
        )
        with patch(
            "builtins.input",
            side_effect=["atacante", "2099-12-01 14:00", "60", "n"],
        ), patch(
            "app.main.executar_fluxo_demonstracao",
            return_value=result,
        ), patch("app.main.agendar_reuniao_da_demonstracao") as schedule, contextlib.redirect_stdout(
            io.StringIO()
        ):
            executar_demonstracao()

        schedule.assert_not_called()

    def test_failed_candidate_selection_does_not_schedule_or_notify(self):
        output = io.StringIO()
        with patch(
            "builtins.input",
            side_effect=["atacante"],
        ), patch(
            "app.main.executar_fluxo_demonstracao",
            side_effect=RuntimeError(
                "Analista selecionou alguém fora da lista do Scout"
            ),
        ), patch("app.main.agendar_reuniao_da_demonstracao") as schedule, contextlib.redirect_stdout(
            output
        ):
            executar_demonstracao()

        schedule.assert_not_called()
        self.assertIn("nenhum evento foi criado", output.getvalue())

    def test_unconfirmed_telegram_status_is_reported_as_partial_failure(self):
        result = SimpleNamespace(
            relatorio="Relatório preliminar",
            candidato_selecionado="Jogador B",
            posicao_alvo="atacante",
        )
        output = io.StringIO()
        with patch(
            "builtins.input",
            side_effect=["atacante", "2099-12-01 14:00", "60", "s"],
        ), patch(
            "app.main.executar_fluxo_demonstracao",
            return_value=result,
        ), patch(
            "app.main.agendar_reuniao_da_demonstracao",
            return_value=(
                "Reunião criada com sucesso! A reunião foi criada, mas a "
                "notificação Telegram não foi confirmada."
            ),
        ), contextlib.redirect_stdout(output):
            executar_demonstracao()

        self.assertIn(
            "notificação Telegram não foi confirmada",
            output.getvalue(),
        )


if __name__ == "__main__":
    unittest.main()
