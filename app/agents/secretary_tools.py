"""Ferramentas de agenda e validação da consulta feita pelo Secretário."""

from agno.exceptions import StopAgentRun
from agno.tools import tool


def ferramentas_secretario(run_context):
    """Restringe as ferramentas à operação autorizada em cada etapa."""
    from app.tools.google_calendar import (
        cancelar_evento,
        criar_evento,
        editar_evento,
        listar_eventos,
        parse_datetime,
    )
    from app.tools.telegram import enviar_mensagem_telegram

    dependencias = run_context.dependencies or {}
    reuniao = dependencias.get("football_demo_meeting")
    if reuniao is not None:
        dados_confirmados = dict(reuniao)
        tentou_criar = False

        @tool(name="criar_evento", stop_after_tool_call=True)
        def criar_reuniao_confirmada() -> str:
            """Cria a reunião confirmada no terminal e notifica o Telegram uma vez."""
            nonlocal tentou_criar
            if tentou_criar:
                raise StopAgentRun("A criação já foi solicitada nesta execução.")
            tentou_criar = True
            return criar_evento(**dados_confirmados)

        return [criar_reuniao_confirmada]

    if dependencias.get("football_calendar_read_only") is not True:
        return [criar_evento, listar_eventos, cancelar_evento, editar_evento, enviar_mensagem_telegram]

    janela = dependencias.get("football_calendar_window")
    janela = dict(janela) if isinstance(janela, dict) else janela

    @tool(name="listar_eventos", stop_after_tool_call=True)
    def consultar_agenda(data_inicio: str, data_fim: str) -> str:
        """Consulta somente o intervalo solicitado, sem criar eventos ou mensagens.

        Args:
            data_inicio: Início informado pelo usuário, em AAAA-MM-DD HH:MM.
            data_fim: Fim informado pelo usuário, em AAAA-MM-DD HH:MM.
        """
        if janela is not None:
            try:
                inicio = parse_datetime(data_inicio)
                fim = parse_datetime(data_fim)
                inicio_pedido = parse_datetime(janela["data_inicio"])
                fim_pedido = parse_datetime(janela["data_fim"])
            except (KeyError, TypeError, ValueError, AttributeError) as error:
                raise StopAgentRun(
                    "Consulta não executada: o intervalo precisa conter datas válidas "
                    "iguais às informadas pelo usuário."
                ) from error
            if inicio != inicio_pedido or fim != fim_pedido:
                raise StopAgentRun(
                    "Consulta não executada: o Secretário tentou usar um intervalo "
                    "diferente do solicitado. Preserve data_inicio e data_fim; "
                    "não amplie a consulta para o dia inteiro."
                )

        return listar_eventos(data_inicio=data_inicio, data_fim=data_fim)

    return [consultar_agenda]


def validar_consulta_secretario(run_output, run_context):
    """Registra se a leitura ocorreu e substitui planos sem consulta por uma falha.

    O Agno pode encerrar o run como COMPLETED mesmo sem uma ferramenta. O
    resultado da consulta é registrado em metadata para a aplicação verificar.
    Este hook não consulta a agenda nem repete ações.
    """
    if (run_context.dependencies or {}).get("football_calendar_read_only") is not True:
        return

    consultas = [f for f in run_output.tools or [] if f.tool_name == "listar_eventos"]
    consulta = consultas[-1] if consultas else None
    retorno = consulta.result if consulta is not None else None
    confirmada = (
        consulta is not None
        and not consulta.tool_call_error
        and isinstance(retorno, str)
        and retorno.strip().startswith("Intervalo consultado:")
        and any(
            linha in retorno
            for linha in (
                "\nNenhum compromisso encontrado nesse período.",
                "\nCompromissos encontrados:",
            )
        )
    )
    run_output.metadata = dict(run_output.metadata or {})
    run_output.metadata["football_calendar_query_valid"] = confirmada
    if confirmada:
        run_output.metadata.pop("football_calendar_query_error", None)
        return

    if consulta is None:
        erro = (
            "Consulta de agenda não executada: o Secretário não chamou listar_eventos. "
            "O horário não foi verificado. Esta execução terminou sem consulta."
        )
    else:
        erro = (
            "Consulta de agenda não confirmada: listar_eventos retornou erro ou uma "
            "resposta sem confirmação. Confira o retorno da ferramenta antes de continuar."
        )
    run_output.metadata["football_calendar_query_error"] = erro
    run_output.content = erro

    # A última resposta também entra no histórico do membro. Não reutilize um
    # plano textual como se ele fosse uma consulta concluída.
    for mensagem in reversed(run_output.messages or []):
        if mensagem.role == "assistant":
            if not mensagem.tool_calls:
                mensagem.content = erro
            break
