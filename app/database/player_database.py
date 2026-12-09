
import sqlite3
import unicodedata
from pathlib import Path
from typing import Annotated, Optional, Tuple

from agno.run import RunContext
from pydantic import Field


# CONFIGURAÇÕES ================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "football_staff_ai.db"
DEFAULT_SEASON = 2024
DEFAULT_LEAGUE_ID = 71


# CONEXÃO COM O BANCO ==========================================

def executar_consulta(sql: str, parametros: tuple = ()):
    """Executa uma consulta e retorna os registros encontrados."""

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Banco de jogadores não encontrado: {DB_PATH}"
        )

    conexao = sqlite3.connect(DB_PATH)
    conexao.row_factory = sqlite3.Row
    conexao.create_function(
        "normalizar", 1, lambda valor: normalizar_texto(valor or ""),
        deterministic=True,
    )

    try:
        return conexao.execute(sql, parametros).fetchall()
    finally:
        conexao.close()


def normalizar_texto(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(
        caractere for caractere in texto
        if not unicodedata.combining(caractere)
    )


def normalizar_posicao(posicao: str) -> str:
    """
    Converte posições utilizadas pelo usuário
    para as categorias da API-Football.
    """

    posicao = normalizar_texto(posicao.strip())

    equivalencias = {
        "goleiro": "goalkeeper",
        "zagueiro": "defender",
        "lateral": "defender",
        "defensor": "defender",
        "volante": "midfielder",
        "meia": "midfielder",
        "meio-campista": "midfielder",
        "meio campista": "midfielder",
        "atacante": "attacker",
        "centroavante": "attacker",
        "ponta": "attacker",
        "extremo": "attacker",
    }

    return equivalencias.get(posicao, posicao)


def formatar_valor(valor) -> str:
    return "Não disponível" if valor is None else str(valor)


def resolver_escopo(
    temporada: int,
    liga_id: int,
    run_context: Optional[RunContext]
) -> Tuple[int, int]:
    dependencias = getattr(run_context, "dependencies", None) or {}
    escopo = dependencias.get("football_scope")
    if escopo is None:
        return temporada, liga_id

    if not isinstance(escopo, dict):
        raise ValueError("A dependência football_scope precisa ser um objeto.")

    try:
        temporada = int(escopo["season"])
        liga_id = int(escopo["league_id"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "football_scope precisa informar season e league_id inteiros."
        ) from error

    return temporada, liga_id


# FORMATAR RESULTADOS ==========================================

def formatar_jogador(jogador) -> str:
    return (
        f"\nJogador: {jogador['name']}\n"
        f"ID: {jogador['player_id']}\n"
        f"Equipe: {jogador['team']}\n"
        f"Posição registrada: {formatar_valor(jogador['position'])}\n"
        f"Idade: {formatar_valor(jogador['age'])}\n"
        f"Nacionalidade: {formatar_valor(jogador['nationality'])}\n"
        f"Temporada: {jogador['season']}\n"
        f"Competição ID: {jogador['league_id']}\n"
        f"Partidas: {formatar_valor(jogador['appearances'])}\n"
        f"Titularidades: {formatar_valor(jogador['starts'])}\n"
        f"Minutos: {formatar_valor(jogador['minutes'])}\n"
        f"Nota média: {formatar_valor(jogador['rating'])}\n"
        f"Gols: {formatar_valor(jogador['goals'])}\n"
        f"Assistências: {formatar_valor(jogador['assists'])}\n"
        f"Finalizações: {formatar_valor(jogador['shots_total'])}\n"
        f"Finalizações no alvo: {formatar_valor(jogador['shots_on'])}\n"
        f"Passes: {formatar_valor(jogador['passes_total'])}\n"
        f"Passes-chave: {formatar_valor(jogador['passes_key'])}\n"
        f"Precisão de passe: {formatar_valor(jogador['passes_accuracy'])}\n"
        f"Desarmes: {formatar_valor(jogador['tackles_total'])}\n"
        f"Interceptações: {formatar_valor(jogador['tackles_interceptions'])}\n"
        f"Duelos: {formatar_valor(jogador['duels_total'])}\n"
        f"Duelos ganhos: {formatar_valor(jogador['duels_won'])}\n"
        f"Dribles tentados: {formatar_valor(jogador['dribbles_attempts'])}\n"
        f"Dribles certos: {formatar_valor(jogador['dribbles_success'])}\n"
    )


# BUSCAR JOGADORES =============================================

def buscar_jogadores(
    posicao: Optional[str] = "",
    idade_minima: Optional[int] = None,
    idade_maxima: Optional[int] = None,
    equipe: Optional[str] = "",
    temporada: Optional[int] = DEFAULT_SEASON,
    liga_id: Optional[int] = DEFAULT_LEAGUE_ID,
    minutos_minimos: Optional[int] = 0,
    nome: Optional[str] = "",
    limite: Optional[int] = 10,
    run_context: Optional[RunContext] = None
) -> str:
    """
    Busca jogadores no banco de dados do Brasileirão.

    Pode filtrar por posição, idade, equipe, nome e minutos.

    Posições aceitas incluem goleiro, zagueiro, lateral,
    volante, meia, atacante e as categorias da API-Football.

    Utilize apenas os dados efetivamente encontrados no banco.
    """

    if temporada is None:
        temporada = DEFAULT_SEASON
    if liga_id is None:
        liga_id = DEFAULT_LEAGUE_ID
    if limite is None:
        limite = 10

    temporada, liga_id = resolver_escopo(temporada, liga_id, run_context)
    posicao = posicao or ""
    equipe = equipe or ""
    nome = nome or ""
    if minutos_minimos is None:
        minutos_minimos = 0

    sql = """
        SELECT
            p.player_id,
            p.name,
            p.nationality,
            COALESCE(ps.age, p.age) AS age,
            t.name AS team,
            ps.position,
            ps.season,
            ps.league_id,
            ps.appearances,
            ps.starts,
            ps.minutes,
            ps.rating,
            ps.goals,
            ps.assists,
            ps.shots_total,
            ps.shots_on,
            ps.passes_total,
            ps.passes_key,
            ps.passes_accuracy,
            ps.tackles_total,
            ps.tackles_interceptions,
            ps.duels_total,
            ps.duels_won,
            ps.dribbles_attempts,
            ps.dribbles_success

        FROM player_statistics ps

        JOIN players p
            ON p.player_id = ps.player_id

        JOIN teams t
            ON t.team_id = ps.team_id

        WHERE ps.season = ?
          AND ps.league_id = ?
          AND COALESCE(ps.minutes, 0) >= ?
    """

    parametros = [temporada, liga_id, minutos_minimos]
    posicao_solicitada = normalizar_texto(posicao.strip())

    if posicao.strip():
        posicao = normalizar_posicao(posicao)
        sql += " AND LOWER(ps.position) LIKE ?"
        parametros.append(f"%{posicao}%")

    if idade_minima is not None:
        sql += " AND COALESCE(ps.age, p.age) >= ?"
        parametros.append(idade_minima)

    if idade_maxima is not None:
        sql += " AND COALESCE(ps.age, p.age) <= ?"
        parametros.append(idade_maxima)

    if equipe.strip():
        sql += " AND normalizar(t.name) LIKE ?"
        parametros.append(f"%{normalizar_texto(equipe.strip())}%")

    if nome.strip():
        sql += " AND normalizar(p.name) LIKE ?"
        parametros.append(f"%{normalizar_texto(nome.strip())}%")

    limite = max(1, min(limite, 30))

    sql += """
        ORDER BY
            CASE WHEN ps.rating IS NULL THEN 1 ELSE 0 END,
            ps.rating DESC,
            ps.minutes DESC
        LIMIT ?
    """

    parametros.append(limite)

    try:
        jogadores = executar_consulta(sql, tuple(parametros))

        if not jogadores:
            return (
                "Nenhum jogador encontrado com os filtros informados. "
                "Verifique posição, temporada, competição e demais critérios."
            )

        resposta = [
            f"Jogadores encontrados: {len(jogadores)}",
            f"Competição ID: {liga_id} | Temporada: {temporada}"
        ]

        if posicao_solicitada == "volante":
            resposta.append(
                "Limitação de posição: o banco registra a categoria genérica "
                "'Midfielder'; esses dados não identificam quais jogadores "
                "atuaram especificamente como volante."
            )

        for jogador in jogadores:
            resposta.append(formatar_jogador(jogador))

        resposta.append(
            "\nFonte: banco SQLite do Football Staff AI, "
            "alimentado pela API-Football."
        )

        return "\n".join(resposta)

    except sqlite3.Error as error:
        return f"Erro na consulta ao banco de jogadores: {error}"

    except FileNotFoundError as error:
        return str(error)


# CONSULTAR JOGADOR ============================================

def consultar_jogador(
    nome: Optional[str] = None,
    temporada: Optional[int] = DEFAULT_SEASON,
    liga_id: Optional[int] = DEFAULT_LEAGUE_ID,
    run_context: Optional[RunContext] = None
) -> str:
    """
    Consulta informações e estatísticas de um jogador específico.

    Informe o nome do jogador e a temporada desejada.
    """

    if not nome or not nome.strip():
        return "Informe o nome do jogador."

    if temporada is None:
        temporada = DEFAULT_SEASON
    if liga_id is None:
        liga_id = DEFAULT_LEAGUE_ID

    temporada, liga_id = resolver_escopo(temporada, liga_id, run_context)

    sql = """
        SELECT
            p.player_id,
            p.name,
            p.nationality,
            COALESCE(ps.age, p.age) AS age,
            t.name AS team,
            ps.position,
            ps.season,
            ps.league_id,
            ps.appearances,
            ps.starts,
            ps.minutes,
            ps.rating,
            ps.goals,
            ps.assists,
            ps.shots_total,
            ps.shots_on,
            ps.passes_total,
            ps.passes_key,
            ps.passes_accuracy,
            ps.tackles_total,
            ps.tackles_interceptions,
            ps.duels_total,
            ps.duels_won,
            ps.dribbles_attempts,
            ps.dribbles_success

        FROM player_statistics ps

        JOIN players p
            ON p.player_id = ps.player_id

        JOIN teams t
            ON t.team_id = ps.team_id

        WHERE normalizar(p.name) LIKE ?
          AND ps.season = ?
          AND ps.league_id = ?

        ORDER BY ps.minutes DESC
        LIMIT 10
    """

    try:
        jogadores = executar_consulta(
            sql,
            (f"%{normalizar_texto(nome.strip())}%", temporada, liga_id)
        )

        if not jogadores:
            return (
                f"Nenhum registro encontrado para '{nome}' "
                f"na competição {liga_id}, temporada {temporada}."
            )

        resposta = [
            f"Registros encontrados para: {nome}",
            f"Competição ID: {liga_id} | Temporada: {temporada}"
        ]

        for jogador in jogadores:
            resposta.append(formatar_jogador(jogador))

        return "\n".join(resposta)

    except sqlite3.Error as error:
        return f"Erro na consulta ao banco: {error}"

    except FileNotFoundError as error:
        return str(error)


def consultar_candidatos(
    nomes: list[str],
    temporada: Annotated[int, Field(strict=True)],
    liga_id: Annotated[int, Field(strict=True)],
    run_context: Optional[RunContext] = None,
) -> str:
    """Consulta de uma vez os candidatos que o Scout já identificou.

    Args:
        nomes: Lista de 1 a 5 nomes completos, como aparecem no resultado do Scout.
        temporada: Ano inteiro da temporada solicitada, por exemplo 2024.
        liga_id: ID inteiro da competição solicitada, por exemplo 71.

    Os nomes são comparados por igualdade, ignorando acentos e maiúsculas.
    Cada registro conserva seu ID e clube; homônimos não são mesclados.
    """
    if not isinstance(nomes, list) or not 1 <= len(nomes) <= 5:
        raise ValueError("nomes precisa ser uma lista com 1 a 5 nomes de jogadores.")
    if any(not isinstance(nome, str) or not nome.strip() for nome in nomes):
        raise ValueError("Cada item de nomes precisa ser um texto não vazio.")

    for campo, valor in (("temporada", temporada), ("liga_id", liga_id)):
        if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
            raise ValueError(f"{campo} precisa ser um número inteiro positivo.")

    # O escopo fixado pela aplicação prevalece, mas nunca converte silenciosamente
    # booleanos, frações ou descrições de tipos em IDs/anos.
    dependencias = getattr(run_context, "dependencies", None) or {}
    escopo = dependencias.get("football_scope")
    if escopo is not None:
        if not isinstance(escopo, dict):
            raise ValueError("A dependência football_scope precisa ser um objeto.")
        for campo in ("season", "league_id"):
            valor = escopo.get(campo)
            if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
                raise ValueError(f"football_scope.{campo} precisa ser um inteiro positivo.")
        temporada, liga_id = escopo["season"], escopo["league_id"]

    solicitados = {}
    for nome in nomes:
        nome = nome.strip()
        solicitados.setdefault(normalizar_texto(nome), nome)

    marcadores = ", ".join("?" for _ in solicitados)
    sql = f"""
        SELECT
            p.player_id,
            p.name,
            p.nationality,
            COALESCE(ps.age, p.age) AS age,
            t.name AS team,
            ps.position,
            ps.season,
            ps.league_id,
            ps.appearances,
            ps.starts,
            ps.minutes,
            ps.rating,
            ps.goals,
            ps.assists,
            ps.shots_total,
            ps.shots_on,
            ps.passes_total,
            ps.passes_key,
            ps.passes_accuracy,
            ps.tackles_total,
            ps.tackles_interceptions,
            ps.duels_total,
            ps.duels_won,
            ps.dribbles_attempts,
            ps.dribbles_success
        FROM player_statistics ps
        JOIN players p ON p.player_id = ps.player_id
        JOIN teams t ON t.team_id = ps.team_id
        WHERE ps.season = ?
          AND ps.league_id = ?
          AND normalizar(TRIM(p.name)) IN ({marcadores})
        ORDER BY p.player_id, ps.minutes DESC, ps.team_id
    """
    registros = executar_consulta(sql, (temporada, liga_id, *solicitados))
    por_nome = {nome: [] for nome in solicitados}
    for registro in registros:
        por_nome[normalizar_texto(registro["name"].strip())].append(registro)

    resposta = [
        f"Consulta dos candidatos | Competição ID: {liga_id} | Temporada: {temporada}",
        "Cada registro conserva jogador, ID e clube. Passagens por clubes não são somadas.",
    ]
    for chave, nome in solicitados.items():
        encontrados = por_nome[chave]
        if not encontrados:
            resposta.append(
                f"Não encontrado: {nome}, na competição {liga_id}, temporada {temporada}."
            )
            continue
        ids = sorted({registro["player_id"] for registro in encontrados})
        if len(ids) > 1:
            resposta.append(
                f"Ambiguidade para {nome}: IDs {', '.join(str(valor) for valor in ids)}. "
                "Confirme o ID e o clube do candidato; os homônimos estão separados abaixo."
            )
        resposta.extend(formatar_jogador(registro) for registro in encontrados)

    resposta.append("Fonte: banco SQLite do Football Staff AI, alimentado pela API-Football.")
    return "\n".join(resposta)


def buscar_candidatos_demo(
    posicao: str,
    minutos_minimos: int = 900,
    temporada: int = DEFAULT_SEASON,
    liga_id: int = DEFAULT_LEAGUE_ID,
    limite: int = 3,
) -> list[dict]:
    """Retorna candidatos distintos para a demonstração guiada.

    A lista é uma triagem por nota média, não uma classificação de adequação
    tática. Para cada jogador, conserva a passagem elegível com mais minutos
    na competição/temporada solicitadas. Não soma estatísticas de clubes.
    Os IDs permanecem disponíveis para validar a escolha do Analista.
    """
    if not isinstance(posicao, str) or not posicao.strip():
        raise ValueError("Informe a posição que deseja avaliar.")
    categoria = normalizar_posicao(posicao)
    if categoria not in {"goalkeeper", "defender", "midfielder", "attacker"}:
        raise ValueError(
            "Posição não reconhecida. Use goleiro, zagueiro, lateral, "
            "volante, meia, atacante, centroavante ou ponta."
        )

    for nome, valor in (
        ("minutos_minimos", minutos_minimos),
        ("temporada", temporada),
        ("liga_id", liga_id),
        ("limite", limite),
    ):
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ValueError(f"{nome} precisa ser um número inteiro.")
    if minutos_minimos < 0:
        raise ValueError("O mínimo de minutos não pode ser negativo.")
    if temporada <= 0 or liga_id <= 0:
        raise ValueError("Temporada e competição precisam ser positivas.")
    if not 1 <= limite <= 30:
        raise ValueError("O limite de candidatos deve estar entre 1 e 30.")

    sql = """
        WITH passagens AS (
            SELECT
                p.player_id,
                ps.team_id,
                p.name,
                p.nationality,
                COALESCE(ps.age, p.age) AS age,
                t.name AS team,
                ps.position,
                ps.season,
                ps.league_id,
                ps.appearances,
                ps.starts,
                ps.minutes,
                ps.rating,
                ps.goals,
                ps.assists,
                ps.shots_total,
                ps.shots_on,
                ps.passes_total,
                ps.passes_key,
                ps.passes_accuracy,
                ps.tackles_total,
                ps.tackles_interceptions,
                ps.duels_total,
                ps.duels_won,
                ps.dribbles_attempts,
                ps.dribbles_success,
                ROW_NUMBER() OVER (
                    PARTITION BY ps.player_id
                    ORDER BY ps.minutes DESC, ps.rating DESC, ps.team_id ASC
                ) AS ordem_passagem
            FROM player_statistics ps
            JOIN players p ON p.player_id = ps.player_id
            JOIN teams t ON t.team_id = ps.team_id
            WHERE ps.season = ?
              AND ps.league_id = ?
              AND LOWER(ps.position) = ?
              AND COALESCE(ps.minutes, 0) >= ?
        )
        SELECT * FROM passagens
        WHERE ordem_passagem = 1
        ORDER BY
            CASE WHEN rating IS NULL THEN 1 ELSE 0 END,
            rating DESC,
            minutes DESC,
            player_id ASC
        LIMIT ?
    """
    registros = executar_consulta(
        sql, (temporada, liga_id, categoria, minutos_minimos, limite)
    )
    candidatos = []
    for registro in registros:
        candidato = dict(registro)
        candidato.pop("ordem_passagem")
        candidatos.append(candidato)
    return candidatos

