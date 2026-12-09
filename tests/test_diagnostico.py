import contextlib
import io
import json
import socket
import subprocess
import sys
import types
import unittest
from unittest.mock import Mock, patch

import httpx
from agno.models.ollama import Ollama
from ollama import Client

from app import diagnostico


@contextlib.contextmanager
def ollama_diagnostico(mensagem=None, indisponivel=False):
    """Mantém Agent, SDK e tool reais; simula somente a fronteira HTTP."""
    requisicoes = []

    def responder(request):
        requisicoes.append(json.loads(request.content))
        if indisponivel:
            raise httpx.ConnectError("Servidor indisponível", request=request)
        if len(requisicoes) > 1:
            raise AssertionError("O diagnóstico deve terminar após uma chamada ao modelo.")
        return httpx.Response(200, json={
            "model": "modelo-teste:7b",
            "created_at": "2026-12-08T00:00:00Z",
            "message": mensagem,
            "done": True,
            "done_reason": "stop",
        })

    cliente = Client(
        host="http://ollama.test", transport=httpx.MockTransport(responder), trust_env=False,
    )
    modulo = types.ModuleType("app.agents.model")
    modulo.criar_modelo = Mock(return_value=Ollama(
        id="modelo-teste:7b", client=cliente, api_key=None,
    ))
    saida = io.StringIO()
    try:
        with patch.dict(sys.modules, {"app.agents.model": modulo}), patch.object(
            socket.socket, "connect", side_effect=AssertionError("Rede bloqueada nos testes"),
        ), contextlib.redirect_stdout(saida):
            yield requisicoes, saida, modulo.criar_modelo
    finally:
        cliente._client.close()


class DiagnosticoTests(unittest.TestCase):
    def test_import_does_not_load_agents_knowledge_database_or_services(self):
        codigo = (
            "import json, sys; from app import diagnostico; "
            "proibidos=('agno', 'app.agents', 'app.knowledge', 'app.database', 'app.tools'); "
            "print(json.dumps([nome for nome in sys.modules "
            "if any(nome == p or nome.startswith(p + '.') for p in proibidos)]))"
        )
        resultado = subprocess.run(
            [sys.executable, "-c", codigo], check=True, capture_output=True, text=True,
        )
        self.assertEqual(json.loads(resultado.stdout), [])

    def test_native_call_executes_real_agno_tool_once(self):
        mensagem = {
            "role": "assistant",
            "content": "",
            "tool_calls": [{
                "function": {"name": diagnostico.TOOL_NAME, "arguments": {}},
            }],
        }
        with ollama_diagnostico(mensagem) as (requisicoes, saida, criar_modelo):
            self.assertTrue(diagnostico.executar_diagnostico())
        self.assertEqual(len(requisicoes), 1)
        self.assertEqual(requisicoes[0]["tools"][0]["function"]["name"], diagnostico.TOOL_NAME)
        self.assertEqual(len(requisicoes[0]["tools"]), 1)
        criar_modelo.assert_called_once_with(max_tokens=128)
        self.assertIn("Modelo: modelo-teste:7b", saida.getvalue())
        self.assertIn("OK: o Agno executou", saida.getvalue())

    def test_printed_json_does_not_count_as_tool_execution(self):
        mensagem = {
            "role": "assistant",
            "content": json.dumps({
                "name": diagnostico.TOOL_NAME,
                "arguments": {},
                "result": diagnostico.TOOL_RESULT,
            }),
        }
        with ollama_diagnostico(mensagem) as (requisicoes, saida, criar_modelo):
            self.assertFalse(diagnostico.executar_diagnostico())
        self.assertEqual(len(requisicoes), 1)
        self.assertIn("Texto ou JSON", saida.getvalue())
        self.assertIn("ollama pull modelo-teste:7b", saida.getvalue())
        self.assertNotIn("OK:", saida.getvalue())

    def test_unavailable_connection_is_reported_without_success(self):
        with ollama_diagnostico(indisponivel=True) as (requisicoes, saida, criar_modelo):
            self.assertFalse(diagnostico.executar_diagnostico())
        self.assertEqual(len(requisicoes), 1)
        self.assertIn("não foi possível concluir", saida.getvalue())
        self.assertIn("Ollama está aberto", saida.getvalue())
        self.assertNotIn("OK:", saida.getvalue())

    def test_main_returns_status_without_exiting_the_caller(self):
        with patch.object(diagnostico, "executar_diagnostico", return_value=True):
            self.assertEqual(diagnostico.main(), 0)
        with patch.object(diagnostico, "executar_diagnostico", return_value=False):
            self.assertEqual(diagnostico.main(), 1)


if __name__ == "__main__":
    unittest.main()
