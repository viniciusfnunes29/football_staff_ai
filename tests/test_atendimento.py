import contextlib
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.ollama import Ollama
from agno.team import Team
from agno.tools import tool
from ollama import Client

from app.agents.atendimento import executar_atendimento


def texto(conteudo):
    return {"role": "assistant", "content": conteudo}


def chamada(nome, **argumentos):
    return {
        "role": "assistant", "content": "",
        "tool_calls": [{"function": {"name": nome, "arguments": argumentos}}],
    }


@contextlib.contextmanager
def equipe_simulada(mensagens, *, secretaria=False, retorno_tool="Jogador A"):
    """Team, Agent e SDK reais; HTTP controlado, banco temporário e rede bloqueada."""
    pendentes = list(mensagens)
    requisicoes = []
    acoes = []
    nome_tool = "criar_evento" if secretaria else "consultar_sqlite_teste"
    nome = "Secretário" if secretaria else "Scout"
    identificador = "secretary_football" if secretaria else "scouting_football"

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

    with tempfile.TemporaryDirectory() as pasta:
        banco = SqliteDb(db_file=str(Path(pasta) / "atendimento-test.db"))
        membro = Agent(
            id=identificador, name=nome, model=modelo(), tools=[ferramenta_local],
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


if __name__ == "__main__":
    unittest.main()
