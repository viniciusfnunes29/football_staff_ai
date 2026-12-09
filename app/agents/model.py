"""Configuração do Ollama compartilhada pela comissão e pela demo."""

import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def criar_modelo(max_tokens: int = 512):
    from agno.models.ollama import Ollama

    return Ollama(
        id=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
        host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        api_key=None,
        # O Team inclui instruções, ferramentas e respostas dos especialistas.
        # Reserve contexto explícito e limite a geração de cada chamada.
        options={"num_predict": max_tokens, "num_ctx": 8192, "temperature": 0},
        keep_alive="10m",
        timeout=300,
    )
