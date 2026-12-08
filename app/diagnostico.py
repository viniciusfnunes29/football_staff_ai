"""Verifica uma chamada nativa de ferramenta, sem carregar a comissão técnica."""


TOOL_NAME = "verificar_chamada_ferramenta"
TOOL_RESULT = "DIAGNOSTICO_AGNO_EXECUTADO"


def _orientacoes(modelo: str) -> None:
    print("Confira se o Ollama está aberto e atualizado e se o modelo suporta tools.")
    print("Para atualizar o modelo configurado, execute no terminal:")
    print(f"  ollama pull {modelo}")
    print("Depois execute novamente: python -m app.diagnostico")


def executar_diagnostico() -> bool:
    """Retorna True somente quando o Agno executa a ferramenta uma única vez."""
    try:
        from agno.agent import Agent
        from agno.run.base import RunStatus
        from agno.tools import tool

        from app.agents.model import criar_modelo
    except ImportError:
        print("Não foi possível carregar as dependências do diagnóstico.")
        print("Execute: python -m pip install -r requirements.txt")
        return False

    modelo = criar_modelo(max_tokens=128)
    print("\nDiagnóstico de ferramentas do Agno")
    print(f"Modelo: {modelo.id}")
    print("Solicitando uma ferramenta local de verificação...")
    execucoes = 0

    @tool(name=TOOL_NAME, stop_after_tool_call=True)
    def verificar_chamada_ferramenta() -> str:
        """Executa uma verificação local e devolve uma confirmação conhecida."""
        nonlocal execucoes
        execucoes += 1
        return TOOL_RESULT

    agente = Agent(
        id="diagnostico_tools",
        name="Diagnóstico de ferramentas",
        model=modelo,
        tools=[verificar_chamada_ferramenta],
        tool_call_limit=1,
        instructions=(
            "Execute a ferramenta verificar_chamada_ferramenta exatamente uma vez. "
            "Use a chamada de ferramenta disponibilizada pela API. "
            "Não escreva exemplos de código, JSON ou uma confirmação por conta própria. "
            "A ferramenta encerra o teste após a execução."
        ),
        db=None,
        add_history_to_context=False,
        enable_agentic_memory=False,
        add_memories_to_context=False,
        search_knowledge=False,
        add_knowledge_to_context=False,
        telemetry=False,
        markdown=False,
    )
    try:
        resposta = agente.run(
            "Execute agora a ferramenta verificar_chamada_ferramenta.",
            stream=False,
            debug_mode=False,
        )
    except Exception as error:
        print(f"FALHA: não foi possível concluir a chamada ao Ollama ({type(error).__name__}).")
        _orientacoes(modelo.id)
        return False

    if resposta.status != RunStatus.completed:
        print("FALHA: não foi possível concluir a chamada ao Ollama.")
        _orientacoes(modelo.id)
        return False

    ferramentas = resposta.tools or []
    confirmado = (
        execucoes == 1
        and len(ferramentas) == 1
        and ferramentas[0].tool_name == TOOL_NAME
        and not ferramentas[0].tool_call_error
        and ferramentas[0].result == TOOL_RESULT
    )
    if confirmado:
        print("OK: o Agno executou a ferramenta local uma vez e registrou seu resultado.")
        print("A chamada nativa funcionou neste teste. Agora você pode ensaiar a demo.")
        return True

    print("FALHA: não foi confirmada uma execução única da ferramenta pelo Agno.")
    print("Texto ou JSON na resposta do modelo não conta como execução de ferramenta.")
    _orientacoes(modelo.id)
    return False


def main() -> int:
    return 0 if executar_diagnostico() else 1


if __name__ == "__main__":
    raise SystemExit(main())
