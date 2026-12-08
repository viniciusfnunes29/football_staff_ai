"""Agent, hook e tools reais; apenas HTTP, registros SQL e documentos são simulados."""

import contextlib
import io
import json
import socket
import sqlite3
import unittest
from unittest.mock import patch

import httpx
from agno.agent import Agent
from agno.models.ollama import Ollama
from agno.run.agent import RunOutput
from ollama import Client

from app.agents.analyst_tools import criar_limite_argumentos_consulta
from app.database.player_database import consultar_candidatos


NOMES = ["R. Garro", "Alan Patrick", "G. de Arrascaeta"]
ARGUMENTOS = {"nomes": NOMES, "temporada": 2024, "liga_id": 71}
SCHEMAS_INVALIDOS = {
    "nomes": {"type": "array"},
    "temporada": {"type": "integer"},
    "liga_id": {"type": "integer"},
}


def chamada(nome="consultar_candidatos", **argumentos):
    return {
        "role": "assistant", "content": "",
        "tool_calls": [{"function": {"name": nome, "arguments": argumentos}}],
    }


def texto(conteudo="Indicação preliminar com os critérios de scouting recuperados."):
    return {"role": "assistant", "content": conteudo}


def registro(player_id, nome):
    campos = (
        "age", "nationality", "appearances", "starts", "goals", "assists",
        "shots_total", "shots_on", "passes_total", "passes_key", "passes_accuracy",
        "tackles_total", "tackles_interceptions", "duels_total", "duels_won",
        "dribbles_attempts", "dribbles_success",
    )
    dados = dict.fromkeys(campos)
    dados.update(
        player_id=player_id, name=nome, team=f"Clube {player_id}",
        position="Midfielder", season=2024, league_id=71, minutes=1200, rating=7.1,
    )
    return dados


@contextlib.contextmanager
def analista_simulado(mensagens, erro_sql=None):
    pendentes = list(mensagens)
    requisicoes = []
    buscas = []

    def responder(request):
        payload = json.loads(request.content)
        requisicoes.append(payload)
        if not pendentes:
            raise AssertionError("O Analista fez uma inferência além do esperado.")
        resposta = {
            "model": "modelo-teste", "created_at": "2026-12-08T00:00:00Z",
            "message": pendentes.pop(0), "done": True, "done_reason": "stop",
        }
        if payload.get("stream"):
            return httpx.Response(
                200, content=json.dumps(resposta) + "\n",
                headers={"content-type": "application/x-ndjson"},
            )
        return httpx.Response(200, json=resposta)

    def recuperar_documentos(query, num_documents=None, **kwargs):
        buscas.append(query)
        return [{
            "name": "Critérios de scouting",
            "content": "Compare a amostra de minutos e a qualidade de passe.",
            "meta_data": {"page": 3},
        }]

    cliente = Client(
        host="http://ollama.test", transport=httpx.MockTransport(responder), trust_env=False,
    )
    agente = Agent(
        id="analyst_football", name="Analista Tático",
        model=Ollama(id="modelo-teste", client=cliente, api_key=None),
        tools=[consultar_candidatos],
        tool_hooks=[criar_limite_argumentos_consulta()],
        knowledge_retriever=recuperar_documentos,
        add_knowledge_to_context=True,
        search_knowledge=True,
        add_history_to_context=False,
        telemetry=False,
    )
    try:
        with patch.object(
            socket.socket, "connect", side_effect=AssertionError("Rede bloqueada nos testes"),
        ), patch(
            "app.database.player_database.executar_consulta",
            return_value=[registro(i, nome) for i, nome in enumerate(NOMES, 1)],
            side_effect=erro_sql,
        ) as consulta, contextlib.redirect_stdout(io.StringIO()):
            yield agente, requisicoes, consulta, buscas
    finally:
        cliente._client.close()


def executar(agente, *, stream=False):
    resultado = agente.run(
        "Compare os candidatos do Scout na competição 71, temporada 2024.",
        user_id="teste", session_id="sessao-teste",
        stream=stream, stream_events=stream, yield_run_output=stream,
    )
    if stream:
        return next(item for item in reversed(list(resultado)) if isinstance(item, RunOutput))
    return resultado


class AnalystToolsTests(unittest.TestCase):
    def test_three_candidates_and_rag_use_real_tools(self):
        mensagens = [
            chamada(**ARGUMENTOS),
            chamada("search_knowledge_base", query="Critérios de meio-campo"),
            texto(),
        ]
        with analista_simulado(mensagens) as (agente, requisicoes, consulta, buscas):
            resposta = executar(agente, stream=True)

        self.assertEqual(len(requisicoes), 3)
        consulta.assert_called_once()
        self.assertEqual(consulta.call_args.args[1], (2024, 71, "r. garro", "alan patrick", "g. de arrascaeta"))
        self.assertEqual(len(buscas), 2)  # Contexto automático e busca solicitada pelo agente.
        self.assertEqual(len(resposta.references), 2)
        self.assertEqual([t.tool_name for t in resposta.tools], ["consultar_candidatos", "search_knowledge_base"])
        self.assertTrue(all(not t.tool_call_error for t in resposta.tools))
        self.assertIn("Critérios de scouting", json.dumps(requisicoes[0], ensure_ascii=False))
        for nome in NOMES:
            self.assertIn(nome, resposta.tools[0].result)

    def test_invalid_arguments_can_be_corrected_once(self):
        with analista_simulado([
            chamada(**SCHEMAS_INVALIDOS), chamada(**ARGUMENTOS), texto(),
        ]) as (agente, requisicoes, consulta, buscas):
            resposta = executar(agente)

        self.assertEqual(len(requisicoes), 3)
        consulta.assert_called_once()
        self.assertEqual([t.tool_call_error for t in resposta.tools], [True, False])
        self.assertIn("Corrija uma vez", resposta.tools[0].result)
        self.assertFalse(resposta.tools[-1].stop_after_tool_call)

    def test_two_invalid_calls_stop_without_another_inference_or_sql(self):
        for stream in (False, True):
            with self.subTest(stream=stream), analista_simulado([
                chamada(**SCHEMAS_INVALIDOS), chamada(**SCHEMAS_INVALIDOS),
            ]) as (agente, requisicoes, consulta, buscas):
                resposta = executar(agente, stream=stream)
                self.assertEqual(len(requisicoes), 2)
                consulta.assert_not_called()
                self.assertEqual([t.tool_call_error for t in resposta.tools], [True, True])
                self.assertTrue(resposta.tools[-1].stop_after_tool_call)
                self.assertIn("duas chamadas", resposta.tools[-1].result)

    def test_business_validation_also_counts_without_guessing_values(self):
        with analista_simulado([
            chamada(nomes=[], temporada=2024, liga_id=71),
            chamada(nomes=["  "], temporada=2024, liga_id=71),
        ]) as (agente, requisicoes, consulta, buscas):
            resposta = executar(agente)

        consulta.assert_not_called()
        self.assertEqual(len(requisicoes), 2)
        self.assertTrue(resposta.tools[-1].stop_after_tool_call)
        self.assertEqual(resposta.tools[0].tool_args["nomes"], [])
        self.assertEqual(resposta.tools[1].tool_args["nomes"], ["  "])

    def test_later_call_in_same_batch_does_not_run_after_stop(self):
        mensagem = chamada(**SCHEMAS_INVALIDOS)
        mensagem["tool_calls"].extend(chamada(**SCHEMAS_INVALIDOS)["tool_calls"])
        mensagem["tool_calls"].extend(chamada(**ARGUMENTOS)["tool_calls"])
        with analista_simulado([mensagem]) as (agente, requisicoes, consulta, buscas):
            resposta = executar(agente, stream=True)

        self.assertEqual(len(requisicoes), 1)
        consulta.assert_not_called()
        self.assertEqual(len(resposta.tools), 3)
        self.assertTrue(all(t.tool_call_error for t in resposta.tools))
        self.assertTrue(resposta.tools[-1].stop_after_tool_call)

    def test_new_run_resets_failure_count_in_same_session(self):
        mensagens = [
            chamada(**SCHEMAS_INVALIDOS), chamada(**SCHEMAS_INVALIDOS),
            chamada(**SCHEMAS_INVALIDOS), chamada(**ARGUMENTOS), texto(),
        ]
        with analista_simulado(mensagens) as (agente, requisicoes, consulta, buscas):
            primeira = executar(agente)
            segunda = executar(agente)

        self.assertNotEqual(primeira.run_id, segunda.run_id)
        self.assertEqual(len(requisicoes), 5)
        consulta.assert_called_once()
        self.assertTrue(primeira.tools[-1].stop_after_tool_call)
        self.assertFalse(segunda.tools[0].stop_after_tool_call)
        self.assertFalse(segunda.tools[-1].tool_call_error)

    def test_rag_search_does_not_erase_failed_sql_attempt(self):
        with analista_simulado([
            chamada(**SCHEMAS_INVALIDOS),
            chamada("search_knowledge_base", query="Critérios"),
            chamada(**SCHEMAS_INVALIDOS),
        ]) as (agente, requisicoes, consulta, buscas):
            resposta = executar(agente)

        self.assertEqual(len(requisicoes), 3)
        consulta.assert_not_called()
        self.assertTrue(resposta.tools[-1].stop_after_tool_call)
        self.assertFalse(resposta.tools[1].tool_call_error)

    def test_missing_database_or_sql_failure_stops_without_retry(self):
        for erro in (FileNotFoundError("ausente"), sqlite3.OperationalError("falha de teste")):
            with self.subTest(erro=type(erro).__name__), analista_simulado([
                chamada(**ARGUMENTOS),
            ], erro_sql=erro) as (agente, requisicoes, consulta, buscas):
                resposta = executar(agente)
                self.assertEqual(len(requisicoes), 1)
                consulta.assert_called_once()
                self.assertTrue(resposta.tools[0].tool_call_error)
                self.assertTrue(resposta.tools[0].stop_after_tool_call)
                self.assertIn("banco", resposta.tools[0].result)


if __name__ == "__main__":
    unittest.main()
