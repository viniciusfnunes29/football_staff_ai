import contextlib
import io
import subprocess
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app import main as cli


def recomendacao():
    return SimpleNamespace(
        relatorio="Relatório com dados e fontes",
        candidato_selecionado="Jogador B",
        posicao_alvo="atacante",
    )


class GuidedMenuTests(unittest.TestCase):
    def test_recommendation_uses_explicit_scope_and_does_not_schedule(self):
        result = recomendacao()
        output = io.StringIO()
        with patch("builtins.input", side_effect=["atacante", ""]), patch(
            "app.main.executar_fluxo_demonstracao", return_value=result
        ) as execute, patch(
            "app.main.agendar_reuniao_da_demonstracao"
        ) as schedule, contextlib.redirect_stdout(output):
            returned = cli.executar_demonstracao()

        self.assertIs(returned, result)
        execute.assert_called_once_with(
            "staff_bahia",
            "football-staff-demonstracao-v2",
            posicao_alvo="atacante",
            league_id=71,
            season=2024,
            minutos_minimos=900,
        )
        schedule.assert_not_called()
        self.assertIn(result.relatorio, output.getvalue())
        self.assertIn("opção 4", output.getvalue())

    def test_empty_position_cancels_before_loading_agents(self):
        with patch("builtins.input", return_value=""), patch(
            "app.main.executar_fluxo_demonstracao"
        ) as execute, contextlib.redirect_stdout(io.StringIO()):
            returned = cli.executar_demonstracao()

        self.assertIsNone(returned)
        execute.assert_not_called()

    def test_invalid_minimum_minutes_never_starts_analysis(self):
        for value in ("-1", "novecentos", "1.5"):
            with self.subTest(value=value), patch(
                "builtins.input", side_effect=["volante", value]
            ), patch(
                "app.main.executar_fluxo_demonstracao"
            ) as execute, contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(cli.executar_demonstracao())
                execute.assert_not_called()

    def test_tactical_question_is_sent_to_the_rag_path(self):
        question = "Quais critérios avaliar em um volante?"
        output = io.StringIO()
        with patch("builtins.input", return_value=question), patch(
            "app.main.responder_pergunta_tatica", return_value="Resposta com fonte."
        ) as respond, contextlib.redirect_stdout(output):
            cli.perguntar_criterios()

        respond.assert_called_once_with(
            cli.USER_ID, cli.SESSION_PERGUNTAS, question
        )
        self.assertIn("Resposta com fonte.", output.getvalue())

    def test_sqlite_lookup_preserves_name_and_uses_fixed_dataset_scope(self):
        with patch("builtins.input", return_value="Éverton Ribeiro"), patch(
            "app.main.consultar_jogador", return_value="Registros encontrados."
        ) as lookup, contextlib.redirect_stdout(io.StringIO()):
            cli.consultar_jogador_no_menu()

        lookup.assert_called_once_with(
            "Éverton Ribeiro", temporada=2024, liga_id=71
        )

    def test_confirmed_schedule_reuses_selection_without_repeating_recommendation(self):
        result = recomendacao()
        with patch(
            "builtins.input", side_effect=["2099-12-01 14:00", "", "sim"]
        ), patch(
            "app.main.agendar_reuniao_da_demonstracao",
            return_value="Reunião criada; notificação confirmada.",
        ) as schedule, patch(
            "app.main.executar_fluxo_demonstracao"
        ) as execute, contextlib.redirect_stdout(io.StringIO()):
            cli.agendar_ultima_recomendacao(result)

        schedule.assert_called_once_with(
            result, "2099-12-01 14:00", duracao_minutos=60
        )
        execute.assert_not_called()

    def test_nonaffirmative_confirmation_never_schedules(self):
        for confirmation in ("", "n", "talvez"):
            with self.subTest(confirmation=confirmation), patch(
                "builtins.input",
                side_effect=["2099-12-01 14:00", "60", confirmation],
            ), patch(
                "app.main.agendar_reuniao_da_demonstracao"
            ) as schedule, contextlib.redirect_stdout(io.StringIO()):
                cli.agendar_ultima_recomendacao(recomendacao())
                schedule.assert_not_called()

    def test_schedule_without_recommendation_does_not_ask_for_details(self):
        with patch("builtins.input") as user_input, patch(
            "app.main.agendar_reuniao_da_demonstracao"
        ) as schedule, contextlib.redirect_stdout(io.StringIO()):
            cli.agendar_ultima_recomendacao(None)

        user_input.assert_not_called()
        schedule.assert_not_called()

    def test_empty_date_cancels_schedule(self):
        with patch("builtins.input", return_value=""), patch(
            "app.main.agendar_reuniao_da_demonstracao"
        ) as schedule, contextlib.redirect_stdout(io.StringIO()):
            cli.agendar_ultima_recomendacao(recomendacao())

        schedule.assert_not_called()

    def test_invalid_duration_is_rejected_before_confirmation_and_action(self):
        for duration in ("0", "481", "-5", "uma hora"):
            with self.subTest(duration=duration), patch(
                "builtins.input", side_effect=["2099-12-01 14:00", duration]
            ) as user_input, patch(
                "app.main.agendar_reuniao_da_demonstracao"
            ) as schedule, contextlib.redirect_stdout(io.StringIO()):
                cli.agendar_ultima_recomendacao(recomendacao())
                self.assertEqual(user_input.call_count, 2)
                schedule.assert_not_called()

    def test_partial_notification_failure_is_preserved_in_output(self):
        status = "Reunião criada, mas a notificação Telegram não foi confirmada."
        output = io.StringIO()
        with patch(
            "builtins.input", side_effect=["2099-12-01 14:00", "60", "s"]
        ), patch(
            "app.main.agendar_reuniao_da_demonstracao", return_value=status
        ), contextlib.redirect_stdout(output):
            cli.agendar_ultima_recomendacao(recomendacao())

        self.assertIn(status, output.getvalue())

    def test_unexpected_schedule_failure_advises_checking_calendar(self):
        output = io.StringIO()
        with patch(
            "builtins.input", side_effect=["2099-12-01 14:00", "60", "s"]
        ), patch(
            "app.main.agendar_reuniao_da_demonstracao",
            side_effect=RuntimeError("Falha simulada"),
        ), contextlib.redirect_stdout(output):
            cli.agendar_ultima_recomendacao(recomendacao())

        self.assertIn("Confira o calendário antes de tentar novamente", output.getvalue())
        self.assertNotIn("Traceback", output.getvalue())

    def test_failed_new_attempt_discards_previous_recommendation(self):
        output = io.StringIO()
        with patch(
            "builtins.input", side_effect=["1", "1", "4", "0"]
        ), patch(
            "app.main.executar_demonstracao",
            side_effect=[recomendacao(), None],
        ), patch(
            "app.main.agendar_reuniao_da_demonstracao"
        ) as schedule, contextlib.redirect_stdout(output):
            cli.main([])

        schedule.assert_not_called()
        self.assertIn("Faça uma recomendação na opção 1", output.getvalue())

    def test_questions_do_not_discard_last_successful_recommendation(self):
        result = recomendacao()
        with patch(
            "builtins.input", side_effect=["1", "2", "3", "5", "4", "0"]
        ), patch(
            "app.main.executar_demonstracao", return_value=result
        ) as execute, patch(
            "app.main.perguntar_criterios"
        ) as question, patch(
            "app.main.consultar_jogador_no_menu"
        ) as lookup, patch(
            "app.main.mostrar_exemplos"
        ) as examples, patch(
            "app.main.agendar_ultima_recomendacao"
        ) as schedule, contextlib.redirect_stdout(io.StringIO()):
            cli.main([])

        execute.assert_called_once()
        question.assert_called_once()
        lookup.assert_called_once()
        examples.assert_called_once()
        schedule.assert_called_once_with(result)

    def test_free_mode_is_only_selected_explicitly(self):
        with patch("app.main.iniciar_atendimento") as free_mode, patch(
            "builtins.input"
        ) as user_input:
            cli.main(["--livre"])

        free_mode.assert_called_once()
        user_input.assert_not_called()

    def test_diagnostic_mode_calls_lazy_entrypoint_without_opening_menu(self):
        modulo = types.ModuleType("app.diagnostico")
        with patch.object(modulo, "main", create=True, return_value=1) as diagnose, patch.dict(
            sys.modules, {"app.diagnostico": modulo}
        ), patch("builtins.input") as user_input, patch(
            "app.main.iniciar_atendimento"
        ) as free_mode:
            self.assertEqual(cli.main(["--diagnostico"]), 1)

        diagnose.assert_called_once_with()
        user_input.assert_not_called()
        free_mode.assert_not_called()

    def test_menu_and_examples_do_not_import_agent_or_rag_modules(self):
        code = """
import contextlib, io, sys
from unittest.mock import patch
from app.main import main
with patch("builtins.input", side_effect=["5", "0"]), contextlib.redirect_stdout(io.StringIO()):
    main([])
for prefix in ("app.agents", "app.knowledge", "ollama", "sentence_transformers", "chromadb"):
    assert not any(name == prefix or name.startswith(prefix + ".") for name in sys.modules), prefix
"""
        completed = subprocess.run(
            [sys.executable, "-c", code],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_sqlite_menu_does_not_import_model_or_vector_database(self):
        code = """
import contextlib, io, sys
from unittest.mock import patch
from app.main import consultar_jogador_no_menu
with patch("builtins.input", return_value="Nome de teste"), patch(
    "app.database.player_database.consultar_jogador", return_value="Nenhum registro."
), contextlib.redirect_stdout(io.StringIO()):
    consultar_jogador_no_menu()
for prefix in ("app.agents", "app.knowledge", "ollama", "sentence_transformers", "chromadb"):
    assert not any(name == prefix or name.startswith(prefix + ".") for name in sys.modules), prefix
"""
        completed = subprocess.run(
            [sys.executable, "-c", code],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)


class FreeModeSessionTests(unittest.TestCase):
    def executar_conversa(self, entradas, resultados, uuids):
        modulo = types.ModuleType("app.agents.team")
        modulo.team = object()
        saida = io.StringIO()
        with patch.dict(sys.modules, {"app.agents.team": modulo}), patch(
            "builtins.input", side_effect=entradas
        ), patch("app.main.uuid4", side_effect=[SimpleNamespace(hex=x) for x in uuids]), patch(
            "app.main.executar_atendimento", side_effect=resultados
        ) as executar, contextlib.redirect_stdout(saida):
            cli.iniciar_atendimento()
        return executar.call_args_list, saida.getvalue()

    def test_same_conversation_keeps_session_and_new_command_rotates_it(self):
        normal = SimpleNamespace(reiniciar_sessao=False)
        chamadas, saida = self.executar_conversa(
            ["Olá", "Quais jogadores?", "/nova", "Outro pedido", "sair"],
            [normal, normal, normal], ["primeira", "segunda"],
        )
        sessoes = [chamada.kwargs["session_id"] for chamada in chamadas]
        self.assertEqual(sessoes, [
            "football-staff-atendimento-primeira", "football-staff-atendimento-primeira",
            "football-staff-atendimento-segunda",
        ])
        self.assertIn("registros anteriores foram preservados", saida)

    def test_phantom_delegation_rotates_session_without_retrying_the_request(self):
        chamadas, saida = self.executar_conversa(
            ["Busque um jogador", "Nova tentativa", "sair"],
            [SimpleNamespace(reiniciar_sessao=True), SimpleNamespace(reiniciar_sessao=False)],
            ["falhou", "nova"],
        )
        self.assertEqual([chamada.args[1] for chamada in chamadas], [
            "Busque um jogador", "Nova tentativa",
        ])
        self.assertNotEqual(chamadas[0].kwargs["session_id"], chamadas[1].kwargs["session_id"])
        self.assertIn("Nenhuma tarefa foi repetida automaticamente", saida)

    def test_each_opening_starts_with_a_fresh_session(self):
        normal = SimpleNamespace(reiniciar_sessao=False)
        primeira, _ = self.executar_conversa(["Olá", "sair"], [normal], ["abertura1"])
        segunda, _ = self.executar_conversa(["Olá", "sair"], [normal], ["abertura2"])
        self.assertNotEqual(primeira[0].kwargs["session_id"], segunda[0].kwargs["session_id"])


if __name__ == "__main__":
    unittest.main()

