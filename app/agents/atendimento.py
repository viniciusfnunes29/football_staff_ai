"""Exibe execuções observadas do Team, sem interpretar texto como tool call."""

from dataclasses import dataclass
import re

from agno.run.base import RunStatus
from agno.run.team import TeamRunOutput


DELEGACOES = {"delegate_task_to_member", "delegate_task_to_members"}
FERRAMENTAS_ADMINISTRATIVAS = {
    "listar_eventos", "criar_evento", "editar_evento", "cancelar_evento",
    "enviar_mensagem_telegram",
}
FERRAMENTAS_BANCO = {"buscar_jogadores", "consultar_jogador", "consultar_candidatos"}


@dataclass(frozen=True)
class ResultadoAtendimento:
    reiniciar_sessao: bool = False
    agentes: tuple[str, ...] = ()
    concluido: bool = True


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


def _falhou(ferramenta):
    if ferramenta.tool_call_error:
        return True
    if ferramenta.tool_name == "listar_eventos" and isinstance(ferramenta.result, str):
        return ferramenta.result.lstrip().casefold().startswith((
            "erro:", "erro na consulta ao google calendar:",
        ))
    # As consultas antigas retornam esses erros como texto. A ausência de uma
    # exceção no Agno não transforma uma falha do banco em dados de jogadores.
    return (
        ferramenta.tool_name in FERRAMENTAS_BANCO
        and isinstance(ferramenta.result, str)
        and ferramenta.result.startswith((
            "Erro na consulta ao banco:", "Banco de jogadores não encontrado:",
        ))
    )


def _consulta_agenda_confirmada(membros):
    """Exige o retorno da ferramenta executada pelo Secretário nesta rodada."""
    return any(
        ferramenta.tool_name == "listar_eventos"
        and not _falhou(ferramenta)
        and isinstance(ferramenta.result, str)
        and bool(ferramenta.result.strip())
        for membro in membros
        if getattr(membro, "agent_id", None) == "secretary_football"
        and (getattr(membro, "metadata", None) or {}).get("football_calendar_query_valid") is not False
        for ferramenta in membro.tools or []
    )


def _janela_agenda_explicita(mensagem):
    """Lê somente campos ISO explícitos, sem interpretar datas em linguagem natural."""
    janela = {}
    for campo in ("data_inicio", "data_fim"):
        padrao = (
            rf"(?<!\w)(?:{campo}|\"{campo}\"|'{campo}')\s*[:=]\s*"
            r"(?:\"([^\"]*)\"|'([^']*)'|(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2})(?![\w:+-]))"
        )
        encontrados = list(re.finditer(padrao, mensagem, re.IGNORECASE))
        if len(encontrados) != 1:
            return None
        valor = next(grupo for grupo in encontrados[0].groups() if grupo is not None).strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}", valor):
            return None
        janela[campo] = valor
    return janela


def _alvos_consulta(argumentos):
    valor = argumentos.get("nomes", argumentos.get("nome"))
    if isinstance(valor, str) and valor.strip():
        return {valor.strip().casefold()}
    if isinstance(valor, list) and valor and all(isinstance(nome, str) for nome in valor):
        return {nome.strip().casefold() for nome in valor if nome.strip()} or None
    return None


def _consulta_recuperada(falha, posteriores):
    """Uma consulta de outro candidato/escopo não corrige uma consulta que falhou."""
    argumentos = falha.tool_args or {}
    alvos = _alvos_consulta(argumentos)
    encontrados = set()
    for consulta in posteriores:
        if consulta.tool_name != falha.tool_name or _falhou(consulta):
            continue
        novos = consulta.tool_args or {}
        # Não há como aproveitar um schema enviado no lugar de um valor. Os
        # valores válidos da tentativa anterior, porém, precisam ser mantidos.
        filtros = {
            chave: valor for chave, valor in argumentos.items()
            if chave not in {"nome", "nomes"} and type(valor) in {str, int, float, bool}
        }
        if any(novos.get(chave) != valor for chave, valor in filtros.items()):
            continue
        if alvos is None:
            return True
        encontrados.update(_alvos_consulta(novos) or set())
    return bool(alvos) and alvos.issubset(encontrados)


def _avaliar_falhas(resposta, membros):
    """Mostra falhas antes da conclusão e identifica consultas ainda incompletas."""
    incompletos = []
    for execucao in (resposta, *membros):
        ferramentas = execucao.tools or []
        erros = [f for f in ferramentas if _falhou(f)]
        if not erros:
            continue
        print(
            f"\nAtenção: {_nome(execucao)} teve falha em "
            f"{', '.join(dict.fromkeys(f.tool_name or 'ferramenta' for f in erros))}."
        )
        pendentes = [
            f for i, f in enumerate(ferramentas)
            if f.tool_name in FERRAMENTAS_BANCO and _falhou(f)
            and not _consulta_recuperada(f, ferramentas[i + 1:])
        ]
        if pendentes:
            incompletos.append(_nome(execucao))
            print("Há consulta ao banco com falha que não foi corrigida nesta execução.")
        elif any(f.tool_name in FERRAMENTAS_BANCO for f in erros):
            print(
                "A consulta ao banco foi repetida com os parâmetros corrigidos e terminou "
                "sem erro de chamada. A falha anterior continua registrada."
            )
    return tuple(dict.fromkeys(incompletos))


def _mostrar_execucoes(resposta, membros):
    print("\nExecução registrada pelo Agno:")
    if not membros:
        print("- Nenhum especialista foi executado nesta resposta.")
    for membro in membros:
        estado = getattr(membro.status, "value", str(membro.status))
        ferramentas = [
            f"{f.tool_name or 'sem nome'} [{'erro' if _falhou(f) else 'sem erro de chamada'}]"
            for f in membro.tools or []
        ]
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
    consulta_agenda_esperada = bool(re.search(r"\blistar_eventos\b", mensagem, re.IGNORECASE))
    janela_agenda = _janela_agenda_explicita(mensagem) if consulta_agenda_esperada else None
    print("\nManager: processando o pedido...")
    retorno = team.run(
        mensagem,
        user_id=user_id,
        session_id=session_id,
        dependencies={
            "football_calendar_read_only": consulta_agenda_esperada,
            "football_calendar_window": janela_agenda,
        },
        add_history_to_context=True,
        # O Secretário valida a consulta em um post-hook. Sem streaming, essa
        # validação ocorre antes de o Manager receber o texto do especialista.
        stream=not consulta_agenda_esperada,
        stream_events=not consulta_agenda_esperada,
        yield_run_output=not consulta_agenda_esperada,
        debug_mode=False,
    )
    eventos = (retorno,) if isinstance(retorno, TeamRunOutput) else retorno
    for evento in eventos:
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
        return ResultadoAtendimento(reiniciar_sessao=True, concluido=False)

    consultas_incompletas = _avaliar_falhas(resposta, membros)

    if resposta.status != RunStatus.completed:
        _mostrar_execucoes(resposta, membros)
        estado = getattr(resposta.status, "value", str(resposta.status))
        raise RuntimeError(f"O atendimento terminou com estado {estado}; não há resposta concluída.")

    if consultas_incompletas:
        print(
            "\nAnálise incompleta: as consultas de "
            f"{', '.join(consultas_incompletas)} ainda têm falhas. "
            "A recomendação final não será apresentada como concluída. "
            "Continue a conversa para corrigir a consulta; nenhuma ação será repetida automaticamente."
        )
        _mostrar_execucoes(resposta, membros)
        return ResultadoAtendimento(agentes=nomes, concluido=False)

    if consulta_agenda_esperada and not _consulta_agenda_confirmada(membros):
        print(
            "\nConsulta de agenda incompleta: o Secretário não retornou uma consulta "
            "válida de listar_eventos. Não confirme a disponibilidade do horário "
            "com essa resposta. Esta rodada terminou; não há consulta aguardando "
            "em segundo plano."
        )
        _mostrar_execucoes(resposta, membros)
        return ResultadoAtendimento(agentes=nomes, concluido=False)

    print("\nResposta do Manager:")
    print(conteudo or "O Manager não forneceu conteúdo na resposta final.")
    _mostrar_execucoes(resposta, membros)
    return ResultadoAtendimento(agentes=nomes)
