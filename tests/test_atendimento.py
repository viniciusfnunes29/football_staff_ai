import contextlib
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.ollama import Ollama
from agno.team import Team
from agno.tools import tool
from ollama import Client

from app.agents.atendimento import _consulta_agenda_confirmada, executar_atendimento


def texto(conteudo):
    return {"role": "assistant", "content": conteudo}


def chamada(nome_ferramenta, **argumentos):
    return {
        "role": "assistant", "content": "",
        "tool_calls": [{"function": {"name": nome_ferramenta, "arguments": argumentos}}],
    }


@contextlib.contextmanager
def equipe_simulada(
    mensagens, *, secretaria=False, retorno_tool="Jogador A", banco_tipado=False,
    consulta_agenda=False,
):
    """Team, Agent e SDK reais; HTTP controlado, banco temporário e rede bloqueada."""
    pendentes = list(mensagens)
    requisicoes = []
    acoes = []
    nome_tool = "criar_evento" if secretaria else "consultar_sqlite_teste"
    if consulta_agenda:
        nome_tool = "listar_eventos"
    nome = "Secretário" if secretaria else "Scout"
    identificador = "secretary_football" if secretaria else "scouting_football"
    if banco_tipado:
        nome_tool = "consultar_jogador"
        nome = "Analista Tático"
        identificador = "analyst_football"

    def responder(request):
        payload = json.loads(request.content)
        requisicoes.append(payload)
        if not pendentes:
            raise AssertionError("Foi feita uma chamada extra ao Ollama.")
        resposta = {
            "model": "qwen2.5:7b", "created_at": "2026-12-08T00:00:00Z",
            "message": pendentes.pop(0), "done": True, "done_reason": "stop",
            "prompt_eval_count": 10, "eval_count": 10, "total_duration": 1000000,
        }
        if payload.get("stream"):
            return httpx.Response(
                200, content=json.dumps(resposta) + "\n",
                headers={"content-type": "application/x-ndjson"},
            )
        return httpx.Response(200, json=resposta)

    cliente = Client(
        host="http://ollama.test", transport=httpx.MockTransport(responder), trust_env=False,
    )

    def modelo():
        return Ollama(id="qwen2.5:7b", client=cliente, api_key=None)

    @tool(name=nome_tool, stop_after_tool_call=True)
    def ferramenta_local() -> str:
        """Retorna o resultado controlado do teste, sem acessar serviços externos."""
        acoes.append(nome_tool)
        return retorno_tool

    @tool(name="consultar_jogador")
    def consulta_tipificada(nome: str, temporada: int, liga_id: int) -> str:
        """Consulta um candidato do teste, com argumentos validados pelo Agno."""
        acoes.append((nome, temporada, liga_id))
        return retorno_tool

    with tempfile.TemporaryDirectory() as pasta:
        banco = SqliteDb(db_file=str(Path(pasta) / "atendimento-test.db"))
        membro = Agent(
            id=identificador, name=nome, model=modelo(),
            tools=[consulta_tipificada if banco_tipado else ferramenta_local],
            telemetry=False,
        )
        equipe = Team(
            id="team_test", name="Manager", model=modelo(), members=[membro],
            db=banco, telemetry=False, enable_agentic_memory=False,
            add_history_to_context=True,
        )
        saida = io.StringIO()
        try:
            with patch.object(
                socket.socket, "connect", side_effect=AssertionError("Rede bloqueada nos testes"),
            ), contextlib.redirect_stdout(saida):
                yield equipe, requisicoes, acoes, saida
        finally:
            banco.db_engine.dispose()
            cliente._client.close()


class AtendimentoTests(unittest.TestCase):
    def test_secretary_validation_can_veto_nonempty_calendar_result(self):
        membro = SimpleNamespace(
            agent_id="secretary_football",
            metadata={"football_calendar_query_valid": False},
            tools=[SimpleNamespace(
                tool_name="listar_eventos", tool_call_error=False,
                result="Intervalo consultado: outro intervalo\nNenhum compromisso encontrado nesse período.",
            )],
        )
        self.assertFalse(_consulta_agenda_confirmada([membro]))

    def test_textual_delegation_is_not_executed_or_presented_as_success(self):
        plano = (
            'Delego: {"name":"delegate_task_to_member","arguments":'
            '{"member_id":"scouting_football","task":"busque"}}. '
            "Agora aguardo as respostas dos especialistas."
        )
        with equipe_simulada([texto(plano)]) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Busque com o Scout", "u", "s")
            registro = equipe.get_last_run_output(session_id="s")

        self.assertTrue(resultado.reiniciar_sessao)
        self.assertEqual(len(requisicoes), 1)
        self.assertEqual(acoes, [])
        self.assertEqual(registro.member_responses, [])
        self.assertFalse(registro.tools)
        self.assertIn("nenhum especialista foi executado", saida.getvalue())
        self.assertIn("nenhum agente está aguardando", saida.getvalue())
        self.assertNotIn(plano, saida.getvalue())
        self.assertNotIn("Resposta do Manager:", saida.getvalue())

    def test_native_delegation_runs_member_and_tool_and_shows_actual_execution(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="scouting_football", task="Busque"),
            chamada("consultar_sqlite_teste"),
            texto("O Scout encontrou o Jogador A."),
        ]
        with equipe_simulada(mensagens) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Busque com o Scout", "u", "s")
            registro = equipe.get_last_run_output(session_id="s")

        self.assertFalse(resultado.reiniciar_sessao)
        self.assertEqual(resultado.agentes, ("Scout",))
        self.assertEqual(len(requisicoes), 3)
        self.assertEqual(acoes, ["consultar_sqlite_teste"])
        self.assertEqual(registro.tools[0].tool_name, "delegate_task_to_member")
        self.assertIn("Scout: execução iniciada", saida.getvalue())
        self.assertIn("Scout: chamando consultar_sqlite_teste", saida.getvalue())
        self.assertIn("ferramentas: consultar_sqlite_teste", saida.getvalue())
        self.assertIn("O Scout encontrou o Jogador A.", saida.getvalue())

    def test_generic_response_does_not_require_a_delegation(self):
        with equipe_simulada([texto("Olá! Qual posição você quer avaliar?")]) as (
            equipe, requisicoes, acoes, saida,
        ):
            resultado = executar_atendimento(equipe, "Olá", "u", "s")

        self.assertFalse(resultado.reiniciar_sessao)
        self.assertEqual(resultado.agentes, ())
        self.assertEqual(acoes, [])
        self.assertIn("Olá! Qual posição você quer avaliar?", saida.getvalue())
        self.assertNotIn("A delegação não foi executada", saida.getvalue())

    def test_calendar_partial_result_is_preserved_without_claiming_external_success(self):
        retorno = "Reunião criada com ID teste; a notificação Telegram não foi confirmada."
        mensagens = [
            chamada("delegate_task_to_member", member_id="secretary_football", task="Agende"),
            chamada("criar_evento"),
            texto("O Secretário terminou a operação."),
        ]
        with equipe_simulada(mensagens, secretaria=True, retorno_tool=retorno) as (
            equipe, requisicoes, acoes, saida,
        ):
            resultado = executar_atendimento(equipe, "Agende a reunião", "u", "s")

        self.assertEqual(resultado.agentes, ("Secretário",))
        self.assertEqual(acoes, ["criar_evento"])
        self.assertEqual(len(requisicoes), 3)
        self.assertIn("Retorno da ferramenta criar_evento:", saida.getvalue())
        self.assertIn(retorno, saida.getvalue())
        self.assertNotIn("Notificação Telegram confirmada", saida.getvalue())

    def test_failed_database_calls_block_the_recommendation_without_restarting_session(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="analyst_football", task="Compare"),
            chamada("consultar_jogador", nome={"type": "string"}, temporada={"type": "integer"}, liga_id=71),
            chamada("consultar_jogador", nome=["Jogador A", "Jogador B"], temporada=2024, liga_id=71),
            texto("Escolhi o Jogador A sem conseguir consultar."),
            texto("Recomendo o Jogador A como resultado concluído."),
        ]
        with equipe_simulada(mensagens, banco_tipado=True) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Compare os candidatos", "u", "s")

        self.assertFalse(resultado.concluido)
        self.assertFalse(resultado.reiniciar_sessao)
        self.assertEqual(resultado.agentes, ("Analista Tático",))
        self.assertEqual(acoes, [])
        self.assertEqual(len(requisicoes), 5)
        self.assertIn("Análise incompleta", saida.getvalue())
        self.assertIn("consultar_jogador [erro]", saida.getvalue())
        self.assertNotIn("Recomendo o Jogador A", saida.getvalue())
        self.assertNotIn("Resposta do Manager:", saida.getvalue())

    def test_corrected_call_for_the_same_candidate_can_complete_with_an_explicit_warning(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="analyst_football", task="Compare"),
            chamada("consultar_jogador", nome="Jogador A", temporada={"type": "integer"}, liga_id=71),
            chamada("consultar_jogador", nome="Jogador A", temporada=2024, liga_id=71),
            texto("O banco retornou os dados do Jogador A."),
            texto("A análise usa os dados consultados do Jogador A."),
        ]
        with equipe_simulada(mensagens, banco_tipado=True) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Compare os candidatos", "u", "s")

        self.assertTrue(resultado.concluido)
        self.assertFalse(resultado.reiniciar_sessao)
        self.assertEqual(acoes, [("Jogador A", 2024, 71)])
        self.assertEqual(len(requisicoes), 5)
        conteudo = saida.getvalue()
        self.assertIn("parâmetros corrigidos", conteudo)
        self.assertIn("consultar_jogador [erro]", conteudo)
        self.assertIn("consultar_jogador [sem erro de chamada]", conteudo)
        self.assertLess(conteudo.index("Atenção:"), conteudo.index("Resposta do Manager:"))
        self.assertIn("A análise usa os dados consultados", conteudo)

    def test_a_different_candidate_does_not_recover_the_failed_query(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="analyst_football", task="Compare"),
            chamada("consultar_jogador", nome="Jogador A", temporada={"type": "integer"}, liga_id=71),
            chamada("consultar_jogador", nome="Jogador B", temporada=2024, liga_id=71),
            texto("Só consegui consultar o Jogador B."),
            texto("Todos foram comparados e recomendo o Jogador B."),
        ]
        with equipe_simulada(mensagens, banco_tipado=True) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Compare A e B", "u", "s")

        self.assertFalse(resultado.concluido)
        self.assertFalse(resultado.reiniciar_sessao)
        self.assertEqual(acoes, [("Jogador B", 2024, 71)])
        self.assertEqual(len(requisicoes), 5)
        self.assertIn("Análise incompleta", saida.getvalue())
        self.assertIn("consultar_jogador [sem erro de chamada]", saida.getvalue())
        self.assertNotIn("Todos foram comparados", saida.getvalue())

    def test_a_different_season_does_not_recover_the_failed_query(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="analyst_football", task="Compare"),
            chamada("consultar_jogador", nome="Jogador A", temporada=2024, liga_id={"type": "integer"}),
            chamada("consultar_jogador", nome="Jogador A", temporada=2023, liga_id=71),
            texto("Consultei outra temporada."),
            texto("Recomendo o Jogador A para a comparação solicitada."),
        ]
        with equipe_simulada(mensagens, banco_tipado=True) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Compare em 2024", "u", "s")

        self.assertFalse(resultado.concluido)
        self.assertEqual(acoes, [("Jogador A", 2023, 71)])
        self.assertEqual(len(requisicoes), 5)
        self.assertIn("Análise incompleta", saida.getvalue())
        self.assertNotIn("Recomendo o Jogador A", saida.getvalue())

    def test_legacy_database_error_string_is_not_treated_as_player_data(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="analyst_football", task="Compare"),
            chamada("consultar_jogador", nome="Jogador A", temporada=2024, liga_id=71),
            texto("A consulta terminou."),
            texto("Recomendo o Jogador A apesar da falha do banco."),
        ]
        with equipe_simulada(
            mensagens, banco_tipado=True, retorno_tool="Erro na consulta ao banco: indisponível",
        ) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Compare em 2024", "u", "s")

        self.assertFalse(resultado.concluido)
        self.assertEqual(acoes, [("Jogador A", 2024, 71)])
        self.assertEqual(len(requisicoes), 4)
        self.assertIn("consultar_jogador [erro]", saida.getvalue())
        self.assertNotIn("Recomendo o Jogador A", saida.getvalue())

    def test_secretary_without_calendar_tool_does_not_confirm_requested_lookup(self):
        plano = "Vou verificar a agenda e aguardo a resposta do Secretário."
        mensagens = [
            chamada("delegate_task_to_member", member_id="secretary_football", task="Consulte"),
            texto("Vou consultar a agenda."),
            texto(plano),
        ]
        with equipe_simulada(mensagens, secretaria=True, consulta_agenda=True) as (
            equipe, requisicoes, acoes, saida,
        ), patch.object(equipe, "run", wraps=equipe.run) as executar:
            resultado = executar_atendimento(equipe, "Peça ao Secretário para usar LISTAR_EVENTOS.", "u", "s")

        self.assertEqual(executar.call_args.kwargs["dependencies"], {
            "football_calendar_read_only": True, "football_calendar_window": None,
        })
        self.assertFalse(executar.call_args.kwargs["stream"])
        self.assertFalse(resultado.concluido)
        self.assertFalse(resultado.reiniciar_sessao)
        self.assertEqual(resultado.agentes, ("Secretário",))
        self.assertEqual(acoes, [])
        self.assertEqual(len(requisicoes), 3)
        self.assertIn("Consulta de agenda incompleta", saida.getvalue())
        self.assertIn("não há consulta aguardando", saida.getvalue())
        self.assertNotIn(plano, saida.getvalue())
        self.assertNotIn("Resposta do Manager:", saida.getvalue())

    def test_calendar_lookup_by_secretary_preserves_actual_result(self):
        retorno = "Compromissos encontrados:\n- 2099-12-10 14:00 | Reunião existente | ID: teste"
        mensagens = [
            chamada("delegate_task_to_member", member_id="secretary_football", task="Consulte"),
            chamada("listar_eventos"),
            texto("Há um compromisso no intervalo consultado."),
        ]
        with equipe_simulada(
            mensagens, secretaria=True, consulta_agenda=True, retorno_tool=retorno,
        ) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Secretário, use listar_eventos.", "u", "s")

        self.assertTrue(resultado.concluido)
        self.assertEqual(acoes, ["listar_eventos"])
        self.assertEqual(len(requisicoes), 3)
        self.assertIn("listar_eventos [sem erro de chamada]", saida.getvalue())
        self.assertIn(retorno, saida.getvalue())
        self.assertIn("Há um compromisso", saida.getvalue())
        self.assertNotIn("Consulta de agenda incompleta", saida.getvalue())

    def test_calendar_error_or_empty_result_does_not_confirm_lookup(self):
        erros = [
            "Erro: a data final precisa ser posterior à inicial.",
            "Erro na consulta ao Google Calendar: indisponível",
            "",
        ]
        for retorno in erros:
            with self.subTest(retorno=retorno), equipe_simulada([
                chamada("delegate_task_to_member", member_id="secretary_football", task="Consulte"),
                chamada("listar_eventos"),
                texto("O horário está livre."),
            ], secretaria=True, consulta_agenda=True, retorno_tool=retorno) as (
                equipe, requisicoes, acoes, saida,
            ):
                resultado = executar_atendimento(equipe, "Use listar_eventos para consultar.", "u", "s")
                self.assertFalse(resultado.concluido)
                self.assertEqual(acoes, ["listar_eventos"])
                self.assertEqual(len(requisicoes), 3)
                self.assertIn("Consulta de agenda incompleta", saida.getvalue())
                self.assertNotIn("O horário está livre.", saida.getvalue())
                if retorno:
                    self.assertIn("listar_eventos [erro]", saida.getvalue())
                    self.assertIn(retorno, saida.getvalue())

    def test_planning_by_secretary_does_not_require_calendar_lookup(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="secretary_football", task="Prepare a pauta"),
            texto("Pauta: revisar os dados disponíveis e as limitações."),
            texto("A pauta será revisar os dados e as limitações."),
        ]
        with equipe_simulada(mensagens, secretaria=True, consulta_agenda=True) as (
            equipe, requisicoes, acoes, saida,
        ), patch.object(equipe, "run", wraps=equipe.run) as executar:
            resultado = executar_atendimento(equipe, "Secretário, prepare uma pauta para discussão.", "u", "s")

        self.assertEqual(executar.call_args.kwargs["dependencies"], {
            "football_calendar_read_only": False, "football_calendar_window": None,
        })
        self.assertTrue(executar.call_args.kwargs["stream"])
        self.assertTrue(resultado.concluido)
        self.assertEqual(acoes, [])
        self.assertEqual(len(requisicoes), 3)
        self.assertIn("A pauta será", saida.getvalue())
        self.assertNotIn("Consulta de agenda incompleta", saida.getvalue())

    def test_calendar_lookup_by_another_member_does_not_count_as_secretary_execution(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="scouting_football", task="Consulte"),
            chamada("listar_eventos"),
            texto("O Secretário verificou o horário."),
        ]
        with equipe_simulada(
            mensagens, consulta_agenda=True,
            retorno_tool="Nenhum compromisso encontrado nesse período.",
        ) as (equipe, requisicoes, acoes, saida):
            resultado = executar_atendimento(equipe, "Secretário, use listar_eventos.", "u", "s")

        self.assertFalse(resultado.concluido)
        self.assertEqual(resultado.agentes, ("Scout",))
        self.assertEqual(acoes, ["listar_eventos"])
        self.assertEqual(len(requisicoes), 3)
        self.assertIn("Consulta de agenda incompleta", saida.getvalue())
        self.assertNotIn("O Secretário verificou o horário.", saida.getvalue())

    def test_explicit_iso_window_is_passed_unchanged_then_cleared_in_next_round(self):
        mensagens = [
            chamada("delegate_task_to_member", member_id="secretary_football", task="Consulte"),
            chamada("listar_eventos"),
            texto("Nenhum compromisso encontrado."),
            chamada("delegate_task_to_member", member_id="secretary_football", task="Prepare uma pauta"),
            texto("Pauta de discussão preparada."),
            texto("Pauta: revisar dados e limitações."),
        ]
        with equipe_simulada(
            mensagens, secretaria=True, consulta_agenda=True,
            retorno_tool="Nenhum compromisso encontrado nesse período.",
        ) as (equipe, requisicoes, acoes, saida), patch.object(
            equipe, "run", wraps=equipe.run,
        ) as executar, patch.object(
            equipe.members[0], "run", wraps=equipe.members[0].run,
        ) as executar_membro:
            primeira = executar_atendimento(
                equipe,
                'Use listar_eventos com data_inicio="2099-12-10 14:00" '
                'e "data_fim": "2099-12-10 14:30".',
                "u", "s",
            )
            segunda = executar_atendimento(equipe, "Prepare uma pauta de discussão.", "u", "s")

        esperado = {
            "football_calendar_read_only": True,
            "football_calendar_window": {
                "data_inicio": "2099-12-10 14:00", "data_fim": "2099-12-10 14:30",
            },
        }
        limpo = {"football_calendar_read_only": False, "football_calendar_window": None}
        self.assertTrue(primeira.concluido)
        self.assertTrue(segunda.concluido)
        self.assertEqual(executar.call_args_list[0].kwargs["dependencies"], esperado)
        self.assertEqual(executar.call_args_list[1].kwargs["dependencies"], limpo)
        self.assertEqual(executar_membro.call_args_list[0].kwargs["dependencies"], esperado)
        self.assertEqual(executar_membro.call_args_list[1].kwargs["dependencies"], limpo)
        self.assertTrue(all(not p.get("stream") for p in requisicoes[:3]))
        self.assertTrue(all(p.get("stream") for p in requisicoes[3:]))
        self.assertEqual(acoes, ["listar_eventos"])

    def test_calendar_window_is_not_inferred_from_natural_language_or_incomplete_fields(self):
        pedidos = [
            "Use listar_eventos amanhã das 14h às 14h30.",
            "Use listar_eventos em 10/12/2099 das 14h às 14h30.",
            "Use listar_eventos com data_inicio=2099-12-10 14:00.",
            "Use listar_eventos com data_inicio=2099-12-10 14:00 e data_fim=2099-12-10 14:30:45.",
        ]
        for pedido in pedidos:
            with self.subTest(pedido=pedido), equipe_simulada([
                chamada("delegate_task_to_member", member_id="secretary_football", task="Consulte"),
                chamada("listar_eventos"),
                texto("Consulta concluída."),
            ], secretaria=True, consulta_agenda=True, retorno_tool="Nenhum compromisso encontrado nesse período.") as (
                equipe, requisicoes, acoes, saida,
            ), patch.object(equipe, "run", wraps=equipe.run) as executar:
                resultado = executar_atendimento(equipe, pedido, "u", "s")
                self.assertTrue(resultado.concluido)
                self.assertEqual(executar.call_args.kwargs["dependencies"], {
                    "football_calendar_read_only": True, "football_calendar_window": None,
                })
                self.assertEqual(acoes, ["listar_eventos"])


if __name__ == "__main__":
    unittest.main()
