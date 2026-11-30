
import sqlite3
import unicodedata
from pathlib import Path


# CONFIGURAÇÕES ================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "football_staff_ai.db"


# CONEXÃO COM O BANCO ==========================================

def executar_consulta(sql: str, parametros: tuple = ()):
    """Executa uma consulta e retorna os registros encontrados."""

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Banco de jogadores não encontrado: {DB_PATH}"
        )

    conexao = sqlite3.connect(DB_PATH)
    conexao.row_factory = sqlite3.Row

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


# FORMATAR RESULTADOS ==========================================

def formatar_jogador(jogador) -> str:
    return (
        f"\nJogador: {jogador['name']}\n"
        f"ID: {jogador['player_id']}\n"
        f"Equipe: {jogador['team']}\n"
        f"Posição: {jogador['position'] or 'Não disponível'}\n"
        f"Idade: {jogador['age'] or 'Não disponível'}\n"
        f"Nacionalidade: {jogador['nationality'] or 'Não disponível'}\n"
        f"Temporada: {jogador['season']}\n"
        f"Competição ID: {jogador['league_id']}\n"
        f"Partidas: {jogador['appearances'] or 0}\n"
        f"Titularidades: {jogador['starts'] or 0}\n"
        f"Minutos: {jogador['minutes'] or 0}\n"
        f"Nota média: {jogador['rating'] or 'Não disponível'}\n"
        f"Gols: {jogador['goals'] or 0}\n"
        f"Assistências: {jogador['assists'] or 0}\n"
        f"Finalizações: {jogador['shots_total'] or 0}\n"
        f"Finalizações no alvo: {jogador['shots_on'] or 0}\n"
        f"Passes: {jogador['passes_total'] or 0}\n"
        f"Passes-chave: {jogador['passes_key'] or 0}\n"
        f"Precisão de passe: {jogador['passes_accuracy'] or 'Não disponível'}\n"
        f"Desarmes: {jogador['tackles_total'] or 0}\n"
        f"Interceptações: {jogador['tackles_interceptions'] or 0}\n"
        f"Duelos: {jogador['duels_total'] or 0}\n"
        f"Duelos ganhos: {jogador['duels_won'] or 0}\n"
        f"Dribles tentados: {jogador['dribbles_attempts'] or 0}\n"
        f"Dribles certos: {jogador['dribbles_success'] or 0}\n"
    )


# BUSCAR JOGADORES =============================================

def buscar_jogadores(
    posicao: str = "",
    idade_minima: int = None,
    idade_maxima: int = None,
    equipe: str = "",
    temporada: int = 2024,
    liga_id: int = 71,
    minutos_minimos: int = 0,
    nome: str = "",
    limite: int = 10
) -> str:
    """
    Busca jogadores no banco de dados do Brasileirão.

    Pode filtrar por posição, idade, equipe, nome e minutos.

    Posições aceitas incluem goleiro, zagueiro, lateral,
    volante, meia, atacante e as categorias da API-Football.

    Utilize apenas os dados efetivamente encontrados no banco.
    """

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
        sql += " AND LOWER(t.name) LIKE ?"
        parametros.append(f"%{equipe.lower().strip()}%")

    if nome.strip():
        sql += " AND LOWER(p.name) LIKE ?"
        parametros.append(f"%{nome.lower().strip()}%")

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
    nome: str,
    temporada: int = 2024,
    liga_id: int = 71
) -> str:
    """
    Consulta informações e estatísticas de um jogador específico.

    Informe o nome do jogador e a temporada desejada.
    """

    if not nome.strip():
        return "Informe o nome do jogador."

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

        WHERE LOWER(p.name) LIKE ?
          AND ps.season = ?
          AND ps.league_id = ?

        ORDER BY ps.minutes DESC
        LIMIT 10
    """

    try:
        jogadores = executar_consulta(
            sql,
            (f"%{nome.lower().strip()}%", temporada, liga_id)
        )

        if not jogadores:
            return (
                f"Nenhum registro encontrado para '{nome}' "
                f"na temporada {temporada}."
            )

        resposta = [
            f"Registros encontrados para: {nome}"
        ]

        for jogador in jogadores:
            resposta.append(formatar_jogador(jogador))

        return "\n".join(resposta)

    except sqlite3.Error as error:
        return f"Erro na consulta ao banco: {error}"

    except FileNotFoundError as error:
        return str(error)
