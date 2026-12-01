from dataclasses import dataclass
from datetime import datetime, timedelta

from agno.agent import Agent
from agno.models.ollama import Ollama
from agno.run.base import RunStatus

from app.agents.analyst import agent as analyst
from app.agents.scout import agent as scout
from app.database.agno_storage import agno_db
from app.database.player_database import (
    DEFAULT_LEAGUE_ID,
    DEFAULT_SEASON,
    buscar_jogadores,
    consultar_jogador,
    normalizar_posicao,
)
from app.knowledge.knowledge_base import knowledge
from app.tools.google_calendar import criar_evento, parse_datetime


demo_model = Ollama(
    id="qwen2.5:7b",
    host="http://localhost:11434",
    api_key=None,
    options={"num_predict": 192},
)

demo_scout = Agent(
    id=scout.id,
    name=scout.name,
    role=scout.role,
    model=demo_model,
    db=agno_db,
    tools=[],
    instructions="""
    Você é o Scout. Use apenas a lista do SQLite recebida. Retorne os nomes
    exatamente como aparecem, na mesma ordem, sem acrescentar candidatos.
    Formato obrigatório: CANDIDATOS: nome 1 | nome 2 | nome 3
    """,
    add_history_to_context=False,
    search_knowledge=False,
    add_knowledge_to_context=False,
    markdown=False,
)

demo_analyst = Agent(
    id=analyst.id,
    name=analyst.name,
    role=analyst.role,
    model=demo_model,
    db=agno_db,
    tools=[],
    instructions="""
    Você é o Analista Tático. Selecione exatamente um jogador entre os
    candidatos listados pelo Scout, usando somente os dados SQLite e os
    critérios RAG fornecidos. Não crie nomes nem estatísticas. Retorne
    somente: SELECIONADO: nome completo
    Se não houver base suficiente, retorne SELECIONADO: NENHUM.
    """,
    add_history_to_context=False,
    search_knowledge=False,
    add_knowledge_to_context=False,
    markdown=False,
)


@dataclass(frozen=True)
class ResultadoDemonstracao:
    posicao_alvo: str
    categoria_api: str
    league_id: int
    season: int
    candidato_selecionado: str
    motivo_selecao: str
    relatorio: str
    fatos_candidatos: str
    fatos_selecionado: str


def _formatar_documentos(documentos) -> str:
    trechos = []
    for documento in documentos[:2]:
        conteudo = getattr(documento, "content", None)
        if not conteudo:
            continue
        titulo = getattr(documento, "name", None) or "Documento metodológico"
        trechos.append(f"Fonte: {titulo}\n{conteudo[:900]}")

    if not trechos:
        raise RuntimeError("O RAG não retornou trechos metodológicos utilizáveis.")

    return "\n\n".join(trechos)


def _executar_agente(agente: Agent, prompt: str, user_id: str, session_id: str) -> str:
    resposta = agente.run(
        prompt,
        user_id=user_id,
        session_id=session_id,
        add_history_to_context=False,
        stream=False,
        debug_mode=False,
    )

    if resposta.status != RunStatus.completed:
        raise RuntimeError(
            f"{agente.name} não concluiu a etapa (status: {resposta.status})."
        )
    if not isinstance(resposta.content, str) or not resposta.content.strip():
        raise RuntimeError(f"{agente.name} não retornou uma análise.")

    return resposta.content.strip()


def _registro_do_jogador(registro: str, nome: str) -> str:
    linhas = registro.splitlines()
    cabecalho = linhas[:2]
    blocos = []
    bloco_atual = []

    for linha in linhas[2:]:
        if linha.lstrip().startswith("Jogador: "):
            if bloco_atual:
                blocos.append(bloco_atual)
            bloco_atual = [linha]
        elif bloco_atual:
            bloco_atual.append(linha)

    if bloco_atual:
        blocos.append(bloco_atual)

    correspondencias = [
        bloco
        for bloco in blocos
        if bloco[0].partition(": ")[2].strip().casefold() == nome.casefold()
    ]
    if not correspondencias:
        raise RuntimeError(
            f"A consulta SQLite não retornou um registro exato para {nome}."
        )

    return "\n".join(cabecalho + correspondencias[0])


def _fatos_resumidos(registro: str, nome: str) -> str:
    registro_exato = _registro_do_jogador(registro, nome)
    campos = (
        "Jogador:",
        "Equipe:",
        "Posição registrada:",
        "Idade:",
        "Minutos:",
        "Nota média:",
        "Gols:",
        "Assistências:",
        "Finalizações:",
        "Finalizações no alvo:",
        "Passes-chave:",
        "Desarmes:",
        "Interceptações:",
        "Duelos ganhos:",
        "Dribles certos:",
    )
    fatos = [
        linha.strip()
        for linha in registro_exato.splitlines()
        if linha.lstrip().startswith(campos)
    ]
    if len(fatos) != len(campos):
        raise RuntimeError(
            f"Faltam campos objetivos necessários para o jogador {nome}."
        )

    return "\n".join(fatos)


def _validar_lista_scout(resposta: str, nomes_sqlite: list[str]) -> None:
    linha = next(
        (linha.strip() for linha in resposta.splitlines()
         if linha.strip().startswith("CANDIDATOS:")),
        None,
    )
    if linha is None:
        raise RuntimeError("Scout não retornou a lista no formato esperado.")

    nomes_scout = [
        nome.strip()
        for nome in linha.partition(":")[2].split("|")
        if nome.strip()
    ]
    if [nome.casefold() for nome in nomes_scout] != [
        nome.casefold() for nome in nomes_sqlite
    ]:
        raise RuntimeError(
            "A lista do Scout divergiu dos nomes retornados pelo SQLite."
        )


def _extrair_selecao_analista(
    resposta: str,
    candidatos: list[str],
) -> tuple[str, str]:
    linhas = [linha.strip() for linha in resposta.splitlines() if linha.strip()]
    if not linhas or not linhas[0].startswith("SELECIONADO:"):
        raise RuntimeError(
            "Analista não informou uma seleção verificável; reunião não agendada."
        )

    nome_escolhido = linhas[0].partition(":")[2].strip()
    if nome_escolhido.casefold() == "nenhum":
        raise RuntimeError(
            "Analista concluiu que os dados são insuficientes; "
            "reunião não agendada."
        )

    nome_confirmado = next(
        (
            nome for nome in candidatos
            if nome.casefold() == nome_escolhido.casefold()
        ),
        None,
    )
    if nome_confirmado is None:
        raise RuntimeError(
            "Analista selecionou alguém fora da lista do Scout; "
            "reunião não agendada."
        )

    motivo = (
        "O Analista selecionou este nome entre os candidatos retornados pelo "
        "Scout. A seleção do modelo não tem validação semântica automática; "
        "confira os dados SQLite antes da reunião."
    )
    return nome_confirmado, motivo


def _consolidar_como_manager(
    posicao_alvo: str,
    categoria_api: str,
    nome_selecionado: str,
    motivo: str,
    fatos_candidatos: str,
    fatos_selecionado: str,
    league_id: int,
    season: int,
) -> str:
    return (
        "### Manager — síntese preliminar\n\n"
        f"Para a busca por **{posicao_alvo}**, o Analista selecionou "
        f"**{nome_selecionado}** entre os nomes retornados pelo Scout. "
        f"O SQLite registra a categoria ampla **{categoria_api}**, que "
        "não necessariamente identifica a função tática específica pedida. "
        "A seleção é preliminar, baseada somente nos dados disponíveis para "
        f"a liga {league_id}, temporada {season}; não constitui decisão de "
        "contratação. O nome selecionado foi validado como integrante da "
        "lista do Scout, mas a justificativa do modelo não é verificada "
        "semanticamente.\n\n"
        "### Scout — candidatos retornados pelo SQLite\n"
        f"{fatos_candidatos}\n\n"
        "### Analista — jogador selecionado\n"
        f"**Seleção:** {motivo}\n\n"
        "Fatos do jogador selecionado — SQLite:\n"
        f"{fatos_selecionado}"
    )


def executar_fluxo_demonstracao(
    user_id: str,
    session_id: str,
    posicao_alvo: str,
    league_id: int = DEFAULT_LEAGUE_ID,
    season: int = DEFAULT_SEASON,
) -> ResultadoDemonstracao:
    if not posicao_alvo.strip():
        raise ValueError("Informe a posição que deseja avaliar.")

    categoria_api = normalizar_posicao(posicao_alvo)
    escopo = f"Competição ID: {league_id} | Temporada: {season}"
    print("Scout: consultando SQLite e RAG...")

    dados_scout = buscar_jogadores(
        posicao=posicao_alvo,
        temporada=season,
        liga_id=league_id,
        limite=3,
    )
    if not dados_scout.startswith("Jogadores encontrados:"):
        raise RuntimeError(f"Scout não encontrou candidatos: {dados_scout}")
    if escopo not in dados_scout:
        raise RuntimeError("A busca do Scout retornou um escopo inesperado.")

    nomes_sqlite = [
        linha.partition(": ")[2].strip()
        for linha in dados_scout.splitlines()
        if linha.startswith("Jogador: ")
    ]
    if not nomes_sqlite:
        raise RuntimeError("A busca do Scout não retornou nomes de jogadores.")

    fatos_scout = "\n\n".join(
        _fatos_resumidos(dados_scout, nome) for nome in nomes_sqlite
    )
    rag_scout = _formatar_documentos(
        knowledge.search(
            f"Critérios de scouting para avaliar jogadores na posição {posicao_alvo}.",
            max_results=2,
        )
    )
    resposta_scout = _executar_agente(
        demo_scout,
        f"""
Posição solicitada: {posicao_alvo}
Escopo confirmado: {escopo}
Shortlist do SQLite, na ordem:
{", ".join(nomes_sqlite)}

Dados:
{fatos_scout}

Critérios RAG:
{rag_scout}

Retorne somente a linha CANDIDATOS: com os nomes exatos do SQLite,
na mesma ordem. Não adicione nenhum nome.
""",
        user_id,
        f"{session_id}-scout",
    )
    _validar_lista_scout(resposta_scout, nomes_sqlite)

    print("Analista Tático: reconsultando os candidatos e selecionando um...")
    fatos_por_nome = {}
    for nome in nomes_sqlite:
        registro = consultar_jogador(
            nome,
            temporada=season,
            liga_id=league_id,
        )
        if not registro.startswith("Registros encontrados para:"):
            raise RuntimeError(
                f"Analista não conseguiu confirmar os dados de {nome}: {registro}"
            )
        if escopo not in registro:
            raise RuntimeError(
                f"Analista recebeu um escopo inesperado para {nome}."
            )
        fatos_por_nome[nome] = _fatos_resumidos(registro, nome)

    dados_analista = "\n\n".join(
        fatos_por_nome[nome] for nome in nomes_sqlite
    )
    rag_analista = _formatar_documentos(
        knowledge.search(
            f"Critérios técnicos e táticos para avaliar {posicao_alvo}.",
            max_results=2,
        )
    )
    resposta_analista = _executar_agente(
        demo_analyst,
        f"""
Posição solicitada: {posicao_alvo}
Escopo: {escopo}
Candidatos retornados pelo Scout: {", ".join(nomes_sqlite)}

Dados reconsultados no SQLite:
{dados_analista}

Critérios RAG:
{rag_analista}

Lista original do Scout:
{resposta_scout}

Selecione exatamente um dos candidatos, com base somente nos dados.
Comece com: SELECIONADO: nome exato
Retorne somente essa linha; não escreva justificativa.
Não invente fatos nem escolha alguém fora da lista.
""",
        user_id,
        f"{session_id}-analista",
    )
    nome_selecionado, motivo = _extrair_selecao_analista(
        resposta_analista,
        nomes_sqlite,
    )
    fatos_selecionado = fatos_por_nome[nome_selecionado]

    relatorio = _consolidar_como_manager(
        posicao_alvo,
        categoria_api,
        nome_selecionado,
        motivo,
        fatos_scout,
        fatos_selecionado,
        league_id,
        season,
    )
    return ResultadoDemonstracao(
        posicao_alvo=posicao_alvo,
        categoria_api=categoria_api,
        league_id=league_id,
        season=season,
        candidato_selecionado=nome_selecionado,
        motivo_selecao=motivo,
        relatorio=relatorio,
        fatos_candidatos=fatos_scout,
        fatos_selecionado=fatos_selecionado,
    )


def agendar_reuniao_da_demonstracao(
    resultado: ResultadoDemonstracao,
    data_inicio: str,
    duracao_minutos: int = 60,
) -> str:
    if duracao_minutos <= 0 or duracao_minutos > 480:
        raise ValueError("A duração deve estar entre 1 e 480 minutos.")

    inicio = parse_datetime(data_inicio)
    if inicio <= datetime.now(inicio.tzinfo):
        raise ValueError("A reunião precisa ser marcada para uma data futura.")

    fim = inicio + timedelta(minutes=duracao_minutos)
    titulo = (
        f"Reunião técnica: avaliar {resultado.candidato_selecionado} "
        f"para {resultado.posicao_alvo}"
    )
    descricao = (
        f"Jogador selecionado pelo Analista: {resultado.candidato_selecionado}\n"
        f"Posição solicitada: {resultado.posicao_alvo}\n"
        f"Competição: {resultado.league_id} | Temporada: {resultado.season}\n\n"
        "Dados SQLite consultados:\n"
        f"{resultado.fatos_selecionado}\n\n"
        "Observação: seleção preliminar; validar a função tática e os dados "
        "antes de qualquer decisão de contratação."
    )

    return criar_evento(
        titulo=titulo,
        data_inicio=inicio.strftime("%Y-%m-%d %H:%M"),
        data_fim=fim.strftime("%Y-%m-%d %H:%M"),
        descricao=descricao,
    )
