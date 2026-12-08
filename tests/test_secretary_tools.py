"""Agno e SDK reais; HTTP do modelo e serviço Calendar simulados, sem rede."""

import contextlib
import io
import json
from pathlib import Path
import socket
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.ollama import Ollama
from agno.run.base import RunStatus
from agno.team import Team
from ollama import Client

from app.agents.secretary_tools import ferramentas_secretario, validar_consulta_secretario


JANELA = {"data_inicio": "2026-12-10 14:00", "data_fim": "2026-12-10 14:30"}
DEPENDENCIAS = {"football_calendar_read_only": True, "football_calendar_window": JANELA}


def chamada(nome="listar_eventos", **argumentos):
    return {
        "role": "assistant", "content": "",
        "tool_calls": [{"function": {"name": nome, "arguments": argumentos}}],
    }


def texto(conteudo="Vou consultar a agenda. Aguardando a resposta do Secretário."):
    return {"role": "assistant", "content": conteudo}


@contextlib.contextmanager
def secretaria_simulada(mensagens, erro_calendario=None, eventos=None):
    pendentes = list(mensagens)
    requisicoes = []

    def responder(request):
        payload = json.loads(request.content)
        requisicoes.append(payload)
        if not pendentes:
            raise AssertionError("O sistema fez uma inferência além do esperado.")
        resposta = {
            "model": "modelo-teste", "created_at": "2026-12-08T00:00:00Z",
            "message": pendentes.pop(0), "done": True, "done_reason": "stop",
        }
        return httpx.Response(200, json=resposta)

    cliente = Client(
        host="http://ollama.test", transport=httpx.MockTransport(responder), trust_env=False,
    )
    modelo = lambda: Ollama(id="modelo-teste", client=cliente, api_key=None)
    service = Mock()
    service.events.return_value.list.return_value.execute.return_value = {"items": eventos or []}

    with tempfile.TemporaryDirectory() as diretorio:
        banco = SqliteDb(db_file=str(Path(diretorio) / "sessoes.db"))
        agente = Agent(
            id="secretary_football", name="Secretário", model=modelo(), db=banco,
            tools=ferramentas_secretario, cache_callables=False,
            post_hooks=[validar_consulta_secretario],
            add_history_to_context=False, enable_agentic_memory=False,
            add_memories_to_context=False, telemetry=False,
        )
        try:
            with patch.object(
                socket.socket, "connect", side_effect=AssertionError("Rede bloqueada nos testes"),
            ), patch(
                "app.tools.google_calendar.get_calendar_service",
                return_value=service, side_effect=erro_calendario,
            ) as obter_service, patch(
                "app.tools.google_calendar.enviar_mensagem_telegram",
                side_effect=AssertionError("Nenhuma mensagem deve ser enviada"),
            ) as enviar, patch(
                "app.tools.telegram.requests.post",
                side_effect=AssertionError("Nenhuma mensagem deve ser enviada"),
            ), contextlib.redirect_stdout(io.StringIO()):
                yield SimpleNamespace(
                    agente=agente, modelo=modelo, banco=banco, requisicoes=requisicoes,
                    service=service, obter_service=obter_service, enviar=enviar,
                )
        finally:
            banco.db_engine.dispose()
            cliente._client.close()


def executar(agente, dependencias=None):
    return agente.run(
        "Consulte somente a agenda no intervalo informado.",
        user_id="teste", session_id="sessao-teste",
        dependencies=DEPENDENCIAS if dependencias is None else dependencias,
        stream=False,
    )


def nomes_ferramentas(requisicao):
    return {f["function"]["name"] for f in requisicao.get("tools", [])}


class SecretaryToolsTests(unittest.TestCase):
    def assert_somente_leitura(self, ambiente):
        for operacao in ("insert", "patch", "update", "delete", "move", "import_"):
            getattr(ambiente.service.events.return_value, operacao).assert_not_called()
        ambiente.enviar.assert_not_called()

    def test_native_read_executes_original_tool_once_and_keeps_interval(self):
        for eventos in ([], [{
            "id": "ocupado", "summary": "Reunião existente", "status": "confirmed",
            "start": {"dateTime": "2026-12-10T14:10:00-03:00"},
        }]):
            with self.subTest(eventos=bool(eventos)), secretaria_simulada(
                [chamada(**JANELA)], eventos=eventos,
            ) as ambiente:
                resposta = executar(ambiente.agente)

                self.assertEqual(len(ambiente.requisicoes), 1)
                self.assertEqual(nomes_ferramentas(ambiente.requisicoes[0]), {"listar_eventos"})
                ambiente.obter_service.assert_called_once()
                ambiente.service.events.return_value.list.assert_called_once_with(
                    calendarId="primary", timeMin="2026-12-10T14:00:00-03:00",
                    timeMax="2026-12-10T14:30:00-03:00", maxResults=50,
                    singleEvents=True, orderBy="startTime",
                )
                self.assertEqual(len(resposta.tools), 1)
                self.assertFalse(resposta.tools[0].tool_call_error)
                self.assertTrue(resposta.tools[0].stop_after_tool_call)
                self.assertTrue(resposta.metadata["football_calendar_query_valid"])
                self.assertIn("Intervalo consultado: 2026-12-10 14:00 até 2026-12-10 14:30", resposta.tools[0].result)
                self.assertIn("Fuso: America/Bahia", resposta.tools[0].result)
                self.assert_somente_leitura(ambiente)

    def test_plan_without_native_tool_is_invalid_and_is_not_saved_as_a_result(self):
        with secretaria_simulada([texto()]) as ambiente:
            resposta = executar(ambiente.agente)
            salvo = ambiente.agente.get_last_run_output(session_id="sessao-teste")

            self.assertEqual(len(ambiente.requisicoes), 1)
            ambiente.obter_service.assert_not_called()
            self.assertFalse(resposta.tools)
            self.assertEqual(resposta.status, RunStatus.completed)
            self.assertFalse(resposta.metadata["football_calendar_query_valid"])
            self.assertIn("não chamou listar_eventos", resposta.content)
            self.assertEqual(resposta.content, resposta.metadata["football_calendar_query_error"])
            self.assertEqual(salvo.content, resposta.content)
            self.assertEqual(salvo.messages[-1].content, resposta.content)
            self.assertNotIn("Aguardando", salvo.messages[-1].content)
            self.assert_somente_leitura(ambiente)

    def test_changed_interval_stops_before_google_without_correcting_arguments(self):
        ampliada = {"data_inicio": "2026-12-10 00:00", "data_fim": "2026-12-11 00:00"}
        with secretaria_simulada([chamada(**ampliada)]) as ambiente:
            resposta = executar(ambiente.agente)

            ambiente.obter_service.assert_not_called()
            self.assertEqual(len(ambiente.requisicoes), 1)
            self.assertEqual(resposta.tools[0].tool_args, ampliada)
            self.assertTrue(resposta.tools[0].tool_call_error)
            self.assertIn("intervalo diferente", resposta.tools[0].result)
            self.assertFalse(resposta.metadata["football_calendar_query_valid"])
            self.assert_somente_leitura(ambiente)

    def test_timezone_equivalent_interval_is_accepted_without_rewriting_arguments(self):
        utc = {"data_inicio": "2026-12-10T17:00:00Z", "data_fim": "2026-12-10T17:30:00Z"}
        with secretaria_simulada([chamada(**utc)]) as ambiente:
            resposta = executar(ambiente.agente)

            self.assertEqual(resposta.tools[0].tool_args, utc)
            self.assertTrue(resposta.metadata["football_calendar_query_valid"])
            ambiente.obter_service.assert_called_once()
            self.assertEqual(
                ambiente.service.events.return_value.list.call_args.kwargs["timeMin"],
                "2026-12-10T14:00:00-03:00",
            )
            self.assert_somente_leitura(ambiente)

    def test_tool_error_text_is_not_a_successful_calendar_read(self):
        with secretaria_simulada(
            [chamada(**JANELA)], erro_calendario=FileNotFoundError("credentials.json ausente"),
        ) as ambiente:
            resposta = executar(ambiente.agente)

            self.assertEqual(len(ambiente.requisicoes), 1)
            self.assertFalse(resposta.tools[0].tool_call_error)
            self.assertTrue(resposta.tools[0].result.startswith("Erro:"))
            self.assertFalse(resposta.metadata["football_calendar_query_valid"])
            self.assertIn("não confirmada", resposta.content)
            ambiente.service.events.return_value.list.assert_not_called()
            self.assert_somente_leitura(ambiente)

    def test_without_bound_window_only_native_tool_dates_are_used(self):
        with secretaria_simulada([chamada(**JANELA)]) as ambiente:
            resposta = executar(ambiente.agente, {"football_calendar_read_only": True})

            self.assertTrue(resposta.metadata["football_calendar_query_valid"])
            self.assertEqual(resposta.tools[0].tool_args, JANELA)
            self.assertEqual(nomes_ferramentas(ambiente.requisicoes[0]), {"listar_eventos"})
            ambiente.obter_service.assert_called_once()
            self.assert_somente_leitura(ambiente)

    def test_read_phase_does_not_expose_or_execute_creation_requested_by_model(self):
        with secretaria_simulada([
            chamada("criar_evento", titulo="Reunião não autorizada", **JANELA), texto(),
        ]) as ambiente:
            resposta = executar(ambiente.agente)

            self.assertTrue(all(nomes_ferramentas(r) == {"listar_eventos"} for r in ambiente.requisicoes))
            ambiente.obter_service.assert_not_called()
            self.assertFalse(resposta.metadata["football_calendar_query_valid"])
            self.assert_somente_leitura(ambiente)

    def test_factory_re_evaluates_phase_in_same_session_without_cached_tools(self):
        with secretaria_simulada([texto(), texto("Aguardo os dados da reunião.")]) as ambiente:
            primeira = executar(ambiente.agente)
            segunda = executar(ambiente.agente, {"football_calendar_read_only": False})

            self.assertEqual(nomes_ferramentas(ambiente.requisicoes[0]), {"listar_eventos"})
            self.assertEqual(nomes_ferramentas(ambiente.requisicoes[1]), {
                "listar_eventos", "criar_evento", "editar_evento", "cancelar_evento",
                "enviar_mensagem_telegram",
            })
            self.assertFalse(primeira.metadata["football_calendar_query_valid"])
            self.assertNotIn("football_calendar_query_valid", segunda.metadata or {})
            self.assertEqual(segunda.content, "Aguardo os dados da reunião.")
            ambiente.obter_service.assert_not_called()
            self.assert_somente_leitura(ambiente)

    def test_failed_tool_does_not_rewrite_an_assistant_message_from_previous_run(self):
        antiga = "A indicação preliminar precisa ser discutida pela comissão."
        ampliada = {"data_inicio": "2026-12-10 00:00", "data_fim": "2026-12-11 00:00"}
        with secretaria_simulada([texto(antiga), chamada(**ampliada)]) as ambiente:
            ambiente.agente.add_history_to_context = True
            primeira = executar(ambiente.agente, {"football_calendar_read_only": False})
            segunda = executar(ambiente.agente)

            self.assertFalse(segunda.metadata["football_calendar_query_valid"])
            self.assertEqual(primeira.content, antiga)
            self.assertTrue(any(m.content == antiga for m in segunda.messages))
            self.assertTrue(segunda.messages[-2].tool_calls)
            self.assertTrue(segunda.tools[0].tool_call_error)
            ambiente.obter_service.assert_not_called()

    def test_nonstream_team_receives_post_hook_failure_and_preserves_member_evidence(self):
        with secretaria_simulada([
            chamada("delegate_task_to_member", member_id="secretary_football", task="Consulte a agenda."),
            texto(), texto("A consulta não aconteceu."),
        ]) as ambiente:
            team = Team(
                id="manager_football", name="Manager", model=ambiente.modelo(),
                members=[ambiente.agente], db=ambiente.banco, telemetry=False,
            )
            resposta = team.run(
                "Peça ao Secretário para usar listar_eventos.",
                user_id="teste", session_id="sessao-team", dependencies=DEPENDENCIAS,
                stream=False,
            )

            self.assertEqual(len(ambiente.requisicoes), 3)
            self.assertEqual(len(resposta.member_responses), 1)
            secretario = resposta.member_responses[0]
            self.assertFalse(secretario.tools)
            self.assertFalse(secretario.metadata["football_calendar_query_valid"])
            self.assertIn("não chamou listar_eventos", secretario.content)
            retornos = [m["content"] for m in ambiente.requisicoes[-1]["messages"] if m["role"] == "tool"]
            self.assertTrue(any(secretario.content in retorno for retorno in retornos))
            self.assertFalse(any("Aguardando" in retorno for retorno in retornos))
            self.assertEqual(secretario.messages[-1].content, secretario.content)
            ambiente.obter_service.assert_not_called()
            self.assert_somente_leitura(ambiente)


if __name__ == "__main__":
    unittest.main()
