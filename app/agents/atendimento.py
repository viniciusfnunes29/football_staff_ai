"""Exibe execuções observadas do Team, sem interpretar texto como tool call."""

from dataclasses import dataclass

from agno.run.base import RunStatus
from agno.run.team import TeamRunOutput


DELEGACOES = {"delegate_task_to_member", "delegate_task_to_members"}
FERRAMENTAS_ADMINISTRATIVAS = {
    "listar_eventos", "criar_evento", "editar_evento", "cancelar_evento",
    "enviar_mensagem_telegram",
}


@dataclass(frozen=True)
class ResultadoAtendimento:
    reiniciar_sessao: bool = False
    agentes: tuple[str, ...] = ()


def _membros_executados(resposta):
    for membro in resposta.member_responses or []:
        yield membro
        if isinstance(membro, TeamRunOutput):
            yield from _membros_executados(membro)


def _nome(resposta):
    return (
        getattr(resposta, "agent_name", None)
        or getattr(resposta, "team_name", None)
        or getattr(resposta, "agent_id", None)
        or getattr(resposta, "team_id", None)
        or "Especialista"
    )


def _mostrar_execucoes(resposta, membros):
    print("\nExecução registrada pelo Agno:")
    if not membros:
        print("- Nenhum especialista foi executado nesta resposta.")
    for membro in membros:
        estado = getattr(membro.status, "value", str(membro.status))
        ferramentas = [f.tool_name or "sem nome" for f in membro.tools or []]
        print(
            f"- {_nome(membro)}: {estado}; ferramentas: "
            f"{', '.join(ferramentas) if ferramentas else 'nenhuma'}."
        )

    # A conclusão do modelo não substitui o resultado da integração. Uma tool
    # pode terminar normalmente e devolver uma falha parcial como texto.
    for execucao in (resposta, *membros):
        for ferramenta in execucao.tools or []:
            if ferramenta.tool_name in FERRAMENTAS_ADMINISTRATIVAS:
                print(f"\nRetorno da ferramenta {ferramenta.tool_name}:")
                print(ferramenta.result or "A ferramenta não retornou confirmação.")


def executar_atendimento(
    team, mensagem: str, user_id: str, session_id: str,
) -> ResultadoAtendimento:
    """Executa uma rodada; uma delegação apenas textual invalida a conversa.

    A flag de retorno orienta o terminal a criar outra sessão sem excluir os
    registros antigos. Nunca repete a rodada, pois ela pode conter ações reais.
    """
    resposta = None
    print("\nManager: processando o pedido...")
    for evento in team.run(
        mensagem,
        user_id=user_id,
        session_id=session_id,
        add_history_to_context=True,
        stream=True,
        stream_events=True,
        yield_run_output=True,
        debug_mode=False,
    ):
        if isinstance(evento, TeamRunOutput):
            resposta = evento
            continue

        tipo = getattr(evento, "event", "")
        if tipo == "RunStarted":
            print(f"{_nome(evento)}: execução iniciada.")
        elif tipo in {"ToolCallStarted", "TeamToolCallStarted"}:
            ferramenta = getattr(evento, "tool", None)
            nome = getattr(ferramenta, "tool_name", None)
            if nome in DELEGACOES:
                alvo = (ferramenta.tool_args or {}).get("member_id", "especialistas")
                print(f"Manager: solicitando delegação para {alvo}.")
            elif nome:
                print(f"{_nome(evento)}: chamando {nome}.")
        elif tipo in {"ToolCallError", "TeamToolCallError"}:
            nome = getattr(getattr(evento, "tool", None), "tool_name", "ferramenta")
            print(f"{_nome(evento)}: erro na chamada de {nome}.")

    if resposta is None:
        raise RuntimeError("O Team encerrou sem fornecer o resultado da execução.")

    membros = tuple(_membros_executados(resposta))
    nomes = tuple(dict.fromkeys(_nome(membro) for membro in membros))
    conteudo = str(resposta.content or "")
    delegacao_textual = any(nome in conteudo.lower() for nome in DELEGACOES)
    if delegacao_textual and not membros:
        print(
            "\nA delegação não foi executada: o Manager escreveu nomes de ferramentas "
            "na resposta, mas nenhum especialista foi executado.\n"
            "Esta execução terminou; nenhum agente está aguardando em segundo plano. "
            "Não copie nem execute os JSONs apresentados pelo modelo.\n"
            "Verifique as chamadas de ferramentas com python -m app.main --diagnostico."
        )
        _mostrar_execucoes(resposta, membros)
        return ResultadoAtendimento(reiniciar_sessao=True)

    if resposta.status != RunStatus.completed:
        _mostrar_execucoes(resposta, membros)
        estado = getattr(resposta.status, "value", str(resposta.status))
        raise RuntimeError(f"O atendimento terminou com estado {estado}; não há resposta concluída.")

    print("\nResposta do Manager:")
    print(conteudo or "O Manager não forneceu conteúdo na resposta final.")
    _mostrar_execucoes(resposta, membros)
    return ResultadoAtendimento(agentes=nomes)
