import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from agno.db.sqlite import SqliteDb
from agno.models.ollama import Ollama
from ollama import Client

from app.agents import demo


def jogador(player_id, nome, equipe="Clube de teste"):
    registro = dict.fromkeys((
        "age", "nationality", "appearances", "starts", "goals", "assists",
        "shots_total", "shots_on", "passes_total", "passes_key", "passes_accuracy",
        "tackles_total", "tackles_interceptions", "duels_total", "duels_won",
        "dribbles_attempts", "dribbles_success",
    ))
    registro.update(
        player_id=player_id, team_id=100 + player_id, name=nome, team=equipe,
        position="Midfielder", season=2024, league_id=71, minutes=1200, rating=7.1,
    )
    return registro


CANDIDATOS = [jogador(1, "Jogador A"), jogador(2, "Jogador B")]
FONTES = (demo.FonteRAG("F1", "Critérios de scouting", "Avalie minutos e qualidade do passe.", "3"),)
TOOL_MESSAGE = {
    "role": "assistant",
    "content": "",
    "tool_calls": [{"function": {"name": "buscar_candidatos_demo", "arguments": {}}}],
}


def escolha(**alteracoes):
    resultado = {
        "player_id": 2,
        "justificativa": "A amostra registrada permite uma avaliação preliminar.",
        "fontes": ["F1"],
        "limitacoes": "A categoria Midfielder não comprova a função de volante.",
    }
    resultado.update(alteracoes)
    return {"role": "assistant", "content": json.dumps(resultado)}


@contextlib.contextmanager
def ollama_simulado(mensagens, candidatos=None):
    """Exercita Agent + SDK Ollama + tool reais; apenas o HTTP e os dados são simulados."""
    requisicoes = []
    pendentes = list(mensagens)

    def responder(request):
        requisicoes.append(json.loads(request.content))
        if not pendentes:
            raise AssertionError("O fluxo fez uma chamada ao modelo além do esperado.")
        return httpx.Response(200, json={
            "model": "qwen2.5:7b", "created_at": "2026-12-08T00:00:00Z",
            "message": pendentes.pop(0), "done": True, "done_reason": "stop",
            "prompt_eval_count": 100, "eval_count": 25,
            "total_duration": 1000000, "load_duration": 1,
            "prompt_eval_duration": 1, "eval_duration": 1,
        })

    cliente = Client(
        host="http://ollama.test", transport=httpx.MockTransport(responder), trust_env=False,
    )
    with tempfile.TemporaryDirectory() as diretorio:
        banco = SqliteDb(db_file=str(Path(diretorio) / "agno-test.db"))
        try:
            with patch.object(
                demo, "_modelo_demo", side_effect=lambda: Ollama(
                    id="qwen2.5:7b", client=cliente, api_key=None,
                ),
            ), patch.object(
                demo, "_banco_agno", return_value=banco,
            ), patch.object(
                demo, "buscar_candidatos_demo",
                return_value=CANDIDATOS if candidatos is None else candidatos,
            ) as consulta, patch.object(
                demo, "_buscar_fontes", return_value=FONTES,
            ) as rag, contextlib.redirect_stdout(io.StringIO()):
                yield requisicoes, consulta, rag
        finally:
            banco.db_engine.dispose()
            cliente._client.close()


class GuidedDemoTests(unittest.TestCase):
    def test_two_model_calls_execute_real_agno_tool_then_analyst(self):
        with ollama_simulado([TOOL_MESSAGE, escolha()]) as (requisicoes, consulta, rag):
            resultado = demo.executar_fluxo_demonstracao("usuario", "sessao", "volante")

        self.assertEqual(len(requisicoes), 2)
        self.assertEqual(
            requisicoes[0]["tools"][0]["function"]["name"], "buscar_candidatos_demo",
        )
        consulta.assert_called_once_with(
            posicao="volante", minutos_minimos=900, temporada=2024, liga_id=71, limite=3,
        )
        rag.assert_called_once()
        self.assertIn("player_id", requisicoes[1]["format"]["properties"])
        self.assertEqual(resultado.candidato_id, 2)
        self.assertEqual(resultado.candidato_selecionado, "Jogador B")
        self.assertIn("amostra registrada", resultado.motivo_selecao)
        self.assertIn("[F1] Critérios de scouting, página 3", resultado.relatorio)
        self.assertIn("1200 min", resultado.relatorio)
        self.assertIn("Critérios de scouting", json.dumps(requisicoes[1], ensure_ascii=False))

    def test_scout_must_call_the_tool_instead_of_claiming_it_did(self):
        with ollama_simulado([{"role": "assistant", "content": "Encontrei três jogadores."}]) as (
            requisicoes, consulta, rag,
        ):
            with self.assertRaisesRegex(RuntimeError, "não executou"):
                demo.executar_fluxo_demonstracao("usuario", "sessao", "volante")
            consulta.assert_not_called()
            rag.assert_not_called()
        self.assertEqual(len(requisicoes), 1)

    def test_empty_database_result_stops_before_rag_and_analyst(self):
        with ollama_simulado([TOOL_MESSAGE], candidatos=[]) as (requisicoes, consulta, rag):
            with self.assertRaisesRegex(RuntimeError, "Nenhum candidato"):
                demo.executar_fluxo_demonstracao("usuario", "sessao", "volante")
            rag.assert_not_called()
        self.assertEqual(len(requisicoes), 1)
        consulta.assert_called_once()

    def test_unknown_id_is_rejected(self):
        with ollama_simulado([TOOL_MESSAGE, escolha(player_id=999)]):
            with self.assertRaisesRegex(RuntimeError, "ID fora da lista"):
                demo.executar_fluxo_demonstracao("usuario", "sessao", "volante")

    def test_unknown_source_is_rejected(self):
        with ollama_simulado([TOOL_MESSAGE, escolha(fontes=["F2"])]):
            with self.assertRaisesRegex(RuntimeError, "fonte que não foi recuperada"):
                demo.executar_fluxo_demonstracao("usuario", "sessao", "volante")

    def test_analyst_can_decline_when_evidence_is_insufficient(self):
        with ollama_simulado([TOOL_MESSAGE, escolha(player_id=None)]):
            with self.assertRaisesRegex(RuntimeError, "não recomendou"):
                demo.executar_fluxo_demonstracao("usuario", "sessao", "volante")

    def test_homonyms_are_distinguished_by_player_id(self):
        candidatos = [jogador(1, "Wesley", "Clube A"), jogador(2, "Wesley", "Clube B")]
        with ollama_simulado([TOOL_MESSAGE, escolha()], candidatos=candidatos):
            resultado = demo.executar_fluxo_demonstracao("usuario", "sessao", "volante")
        self.assertEqual(resultado.candidato_id, 2)
        self.assertIn("Equipe: Clube B", resultado.fatos_selecionado)
        self.assertNotIn("Equipe: Clube A", resultado.fatos_selecionado)

    def test_invalid_inputs_stop_before_calling_the_scout(self):
        with patch.object(demo, "_triagem_scout") as scout:
            for posicao, minutos in [("", 900), ("qualquer coisa", 900), ("volante", -1)]:
                with self.subTest(posicao=posicao, minutos=minutos):
                    with self.assertRaises(ValueError):
                        demo.executar_fluxo_demonstracao(
                            "usuario", "sessao", posicao, minutos_minimos=minutos,
                        )
            scout.assert_not_called()

    def test_tactical_question_makes_only_one_model_call(self):
        mensagem = {
            "role": "assistant",
            "content": json.dumps({"resposta": "Avalie a amostra de minutos.", "fontes": ["F1"]}),
        }
        with ollama_simulado([mensagem]) as (requisicoes, consulta, rag):
            resposta = demo.responder_pergunta_tatica("usuario", "sessao", "Como avaliar um volante?")
            consulta.assert_not_called()
            rag.assert_called_once()
        self.assertEqual(len(requisicoes), 1)
        self.assertIn("Avalie a amostra", resposta)
        self.assertIn("página 3", resposta)

    def test_invalid_structured_response_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "resposta válida"):
            demo._ler_resposta(SimpleNamespace(content="um jogador inventado"), demo.EscolhaAnalista)
        with self.assertRaisesRegex(RuntimeError, "resposta válida"):
            demo._ler_resposta(SimpleNamespace(content={
                "player_id": True, "justificativa": "x", "fontes": ["F1"], "limitacoes": "x",
            }), demo.EscolhaAnalista)


class KnowledgeContextTests(unittest.TestCase):
    def test_empty_knowledge_does_not_become_a_fake_rag_answer(self):
        modulo = types.ModuleType("app.knowledge.knowledge_base")
        modulo.knowledge = SimpleNamespace(search=lambda *args, **kwargs: [])
        with patch.dict(sys.modules, {"app.knowledge.knowledge_base": modulo}):
            with self.assertRaisesRegex(RuntimeError, "não encontrou trechos"):
                demo._buscar_fontes("Critérios para volante")

    def test_retrieved_title_page_and_content_are_preserved(self):
        modulo = types.ModuleType("app.knowledge.knowledge_base")
        modulo.knowledge = SimpleNamespace(search=lambda *args, **kwargs: [
            SimpleNamespace(name="Documento real", content="Trecho do documento.", meta_data={"page": 7}),
        ])
        with patch.dict(sys.modules, {"app.knowledge.knowledge_base": modulo}):
            fontes = demo._buscar_fontes("Critérios")
        self.assertEqual(fontes[0].referencia, "[F1] Documento real, página 7")
        self.assertEqual(fontes[0].trecho, "Trecho do documento.")

    def test_relevant_passage_late_in_a_long_chunk_is_kept(self):
        conteudo = ("Introdução geral. " * 160) + "O volante deve orientar a cobertura defensiva."
        trecho = demo._selecionar_trecho(conteudo, "Critérios para um volante")
        self.assertIn("cobertura defensiva", trecho)
        self.assertLessEqual(len(trecho), 1400)


class DemoCalendarTests(unittest.TestCase):
    @contextlib.contextmanager
    def secretario_simulado(self, mensagem):
        from app.agents.secretary import agent as secretario

        with ollama_simulado([mensagem]) as (requisicoes, _, _), patch.multiple(
            secretario, model=demo._modelo_demo(), db=demo._banco_agno(), telemetry=False,
        ):
            yield requisicoes

    def resultado(self):
        return demo.ResultadoDemonstracao(
            "volante", "midfielder", 71, 2024, "Jogador B", "Critério verificado",
            "Relatório", "Candidatos", "Jogador: Jogador B", candidato_id=2,
        )

    def test_secretary_executes_confirmed_meeting_and_notifies_only_once(self):
        chamada = {"function": {"name": "criar_evento", "arguments": {}}}
        mensagem = {"role": "assistant", "content": "", "tool_calls": [chamada, chamada]}
        service = Mock()
        eventos = service.events.return_value
        eventos.list.return_value.execute.return_value = {"items": []}
        eventos.insert.return_value.execute.return_value = {
            "id": "evento-teste", "summary": "Reunião técnica: avaliar Jogador B para volante",
            "start": {"dateTime": "2099-12-01T14:00:00-03:00"},
        }
        with self.secretario_simulado(mensagem) as requisicoes, patch(
            "app.tools.google_calendar.get_calendar_service", return_value=service,
        ), patch(
            "app.tools.google_calendar.enviar_mensagem_telegram", return_value="Erro de envio",
        ) as notificar:
            retorno = demo.agendar_reuniao_da_demonstracao(
                self.resultado(), "2099-12-01 14:00", duracao_minutos=90,
            )

        self.assertEqual(len(requisicoes), 1)
        self.assertEqual([t["function"]["name"] for t in requisicoes[0]["tools"]], ["criar_evento"])
        eventos.list.assert_called_once()
        eventos.insert.assert_called_once()
        notificar.assert_called_once()
        evento = eventos.insert.call_args.kwargs["body"]
        self.assertEqual(evento["summary"], "Reunião técnica: avaliar Jogador B para volante")
        self.assertIn("(ID 2)", evento["description"])
        self.assertEqual(evento["start"]["dateTime"], "2099-12-01T14:00:00-03:00")
        self.assertEqual(evento["end"]["dateTime"], "2099-12-01T15:30:00-03:00")
        self.assertIn("ID: evento-teste", retorno)
        self.assertIn("a notificação Telegram não foi confirmada", retorno)

    def test_secretary_claim_without_tool_is_not_a_confirmed_booking(self):
        mensagem = {"role": "assistant", "content": "Evento confirmado."}
        with self.secretario_simulado(mensagem), patch("app.tools.google_calendar.criar_evento") as criar:
            with self.assertRaisesRegex(RuntimeError, "não retornou um resultado válido"):
                demo.agendar_reuniao_da_demonstracao(self.resultado(), "2099-12-01 14:00")
            criar.assert_not_called()

    def test_past_date_and_invalid_duration_do_not_create_events(self):
        with patch("app.tools.google_calendar.criar_evento") as criar:
            with self.assertRaisesRegex(ValueError, "data futura"):
                demo.agendar_reuniao_da_demonstracao(self.resultado(), "2000-01-01 14:00")
            for duracao in (0, 481, True):
                with self.subTest(duracao=duracao):
                    with self.assertRaises(ValueError):
                        demo.agendar_reuniao_da_demonstracao(
                            self.resultado(), "2099-12-01 14:00", duracao_minutos=duracao,
                        )
            criar.assert_not_called()


if __name__ == "__main__":
    unittest.main()

