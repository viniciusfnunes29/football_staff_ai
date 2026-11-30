
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DB_PATH = PROJECT_ROOT / "football_staff_ai.db"




class Database:
    def __init__(self):

        self.conexao = sqlite3.connect(DB_PATH)

        self.conexao.execute("PRAGMA foreign_keys = ON")

        self.cursor = self.conexao.cursor()

        self.create_tables()

    def create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS teams (
                team_id INTEGER PRIMARY KEY,
                name TEXT,
                country TEXT,
                logo TEXT,
                founded INTEGER,
                venue TEXT,
                city TEXT,
                capacity INTEGER
            )
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS players (
                player_id INTEGER PRIMARY KEY,
                name TEXT,
                firstname TEXT,
                lastname TEXT,
                nationality TEXT,
                photo TEXT,
                age INTEGER,
                birth_date TEXT,
                birth_place TEXT,
                birth_country TEXT,
                height TEXT,
                weight TEXT,
                injured INTEGER
            )
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS player_statistics (
                player_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                league_id INTEGER NOT NULL,
                season INTEGER NOT NULL,
                age INTEGER,
                position TEXT,
                appearances INTEGER,
                starts INTEGER,
                minutes INTEGER,
                rating REAL,
                goals INTEGER,
                assists INTEGER,
                shots_total INTEGER,
                shots_on INTEGER,
                passes_total INTEGER,
                passes_key INTEGER,
                passes_accuracy INTEGER,
                tackles_total INTEGER,
                tackles_interceptions INTEGER,
                duels_total INTEGER,
                duels_won INTEGER,
                dribbles_attempts INTEGER,
                dribbles_success INTEGER,
                fouls_drawn INTEGER,
                fouls_committed INTEGER,
                yellow_cards INTEGER,
                red_cards INTEGER,
                penalties_won INTEGER,
                penalties_scored INTEGER,
                penalties_missed INTEGER,
                penalties_saved INTEGER,

                PRIMARY KEY (player_id, team_id, league_id, season),

                FOREIGN KEY (player_id) REFERENCES players(player_id),
                FOREIGN KEY (team_id) REFERENCES teams(team_id)
            )
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS team_imports (
                team_id INTEGER NOT NULL,
                league_id INTEGER NOT NULL,
                season INTEGER NOT NULL,
                status TEXT,
                players_count INTEGER,
                imported_at TEXT,
                last_error TEXT,

                PRIMARY KEY (team_id, league_id, season),

                FOREIGN KEY (team_id) REFERENCES teams(team_id)
            )
        """)

        self._migrate_columns()
        self.conexao.commit()

    def _migrate_columns(self):
        migrations = {
            "teams": {
                "logo": "TEXT",
            },
            "players": {
                "firstname": "TEXT",
                "lastname": "TEXT",
                "age": "INTEGER",
                "birth_date": "TEXT",
                "birth_place": "TEXT",
                "birth_country": "TEXT",
                "height": "TEXT",
                "weight": "TEXT",
                "injured": "INTEGER",
            },
            "player_statistics": {
                "starts": "INTEGER",
                "minutes": "INTEGER",
                "rating": "REAL",
                "shots_total": "INTEGER",
                "shots_on": "INTEGER",
                "passes_total": "INTEGER",
                "passes_key": "INTEGER",
                "passes_accuracy": "INTEGER",
                "tackles_total": "INTEGER",
                "tackles_interceptions": "INTEGER",
                "duels_total": "INTEGER",
                "duels_won": "INTEGER",
                "dribbles_attempts": "INTEGER",
                "dribbles_success": "INTEGER",
                "fouls_drawn": "INTEGER",
                "fouls_committed": "INTEGER",
                "penalties_won": "INTEGER",
                "penalties_scored": "INTEGER",
                "penalties_missed": "INTEGER",
                "penalties_saved": "INTEGER",
            },
        }

        for table, columns in migrations.items():
            existing = {
                row[1]
                for row in self.cursor.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }
            for column, column_type in columns.items():
                if column not in existing:
                    self.cursor.execute(
                        f"ALTER TABLE {table} ADD COLUMN {column} {column_type}"
                    )

    def insert_team(self, team_data):
        self.cursor.execute("""
            INSERT INTO teams (team_id, name, country, logo, founded, venue, city, capacity)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(team_id) DO UPDATE SET
                name=excluded.name,
                country=excluded.country,
                logo=excluded.logo,
                founded=excluded.founded,
                venue=excluded.venue,
                city=excluded.city,
                capacity=excluded.capacity
        """, (
            team_data["id"],
            team_data["name"],
            team_data["country"],
            team_data.get("logo"),
            team_data.get("founded"),
            team_data.get("venue"),
            team_data.get("city"),
            team_data.get("capacity")
        ))
        self.conexao.commit()
    def insert_player(self, player_data):
        self.cursor.execute("""
            INSERT INTO players (
                player_id, name, firstname, lastname, nationality, photo,
                age, birth_date, birth_place, birth_country, height, weight, injured
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(player_id) DO UPDATE SET
                name=excluded.name,
                firstname=excluded.firstname,
                lastname=excluded.lastname,
                nationality=excluded.nationality,
                photo=excluded.photo,
                age=excluded.age,
                birth_date=excluded.birth_date,
                birth_place=excluded.birth_place,
                birth_country=excluded.birth_country,
                height=excluded.height,
                weight=excluded.weight,
                injured=excluded.injured
        """, (
            player_data["id"],
            player_data["name"],
            player_data.get("firstname"),
            player_data.get("lastname"),
            player_data.get("nationality"),
            player_data.get("photo"),
            player_data.get("age"),
            player_data.get("birth_date"),
            player_data.get("birth_place"),
            player_data.get("birth_country"),
            player_data.get("height"),
            player_data.get("weight"),
            player_data.get("injured")
        ))
        self.conexao.commit()

    def insert_player_statistics(self, stats_data):

        self.cursor.execute("""
            INSERT INTO player_statistics (
                player_id, team_id, league_id, season,
                age, position, appearances, starts, minutes, rating,
                goals, assists, shots_total, shots_on,
                passes_total, passes_key, passes_accuracy,
                tackles_total, tackles_interceptions,
                duels_total, duels_won,
                dribbles_attempts, dribbles_success,
                fouls_drawn, fouls_committed,
                yellow_cards, red_cards,
                penalties_won, penalties_scored, penalties_missed, penalties_saved
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(player_id, team_id, league_id, season)
            DO UPDATE SET
                age = excluded.age,
                position = excluded.position,
                appearances = excluded.appearances,
                starts = excluded.starts,
                minutes = excluded.minutes,
                rating = excluded.rating,
                goals = excluded.goals,
                assists = excluded.assists,
                shots_total = excluded.shots_total,
                shots_on = excluded.shots_on,
                passes_total = excluded.passes_total,
                passes_key = excluded.passes_key,
                passes_accuracy = excluded.passes_accuracy,
                tackles_total = excluded.tackles_total,
                tackles_interceptions = excluded.tackles_interceptions,
                duels_total = excluded.duels_total,
                duels_won = excluded.duels_won,
                dribbles_attempts = excluded.dribbles_attempts,
                dribbles_success = excluded.dribbles_success,
                fouls_drawn = excluded.fouls_drawn,
                fouls_committed = excluded.fouls_committed,
                yellow_cards = excluded.yellow_cards,
                red_cards = excluded.red_cards,
                penalties_won = excluded.penalties_won,
                penalties_scored = excluded.penalties_scored,
                penalties_missed = excluded.penalties_missed,
                penalties_saved = excluded.penalties_saved
        """, (
            stats_data["id"],
            stats_data["team_id"],
            stats_data["league_id"],
            stats_data["season"],
            stats_data.get("age"),
            stats_data.get("position"),
            stats_data.get("appearances"),
            stats_data.get("starts"),
            stats_data.get("minutes"),
            stats_data.get("rating"),
            stats_data.get("goals"),
            stats_data.get("assists"),
            stats_data.get("shots_total"),
            stats_data.get("shots_on"),
            stats_data.get("passes_total"),
            stats_data.get("passes_key"),
            stats_data.get("passes_accuracy"),
            stats_data.get("tackles_total"),
            stats_data.get("tackles_interceptions"),
            stats_data.get("duels_total"),
            stats_data.get("duels_won"),
            stats_data.get("dribbles_attempts"),
            stats_data.get("dribbles_success"),
            stats_data.get("fouls_drawn"),
            stats_data.get("fouls_committed"),
            stats_data.get("yellow_cards"),
            stats_data.get("red_cards"),
            stats_data.get("penalties_won"),
            stats_data.get("penalties_scored"),
            stats_data.get("penalties_missed"),
            stats_data.get("penalties_saved")
        ))

        self.conexao.commit()
    def mark_team_import_status(self, team_id, league_id, season, status, players_count=None, last_error=None):
        self.cursor.execute("""
            INSERT INTO team_imports (team_id, league_id, season, status, players_count, imported_at, last_error)
            VALUES (?, ?, ?, ?, ?, datetime('now'), ?)
            ON CONFLICT(team_id, league_id, season) DO UPDATE SET
                status=excluded.status,
                players_count=excluded.players_count,
                imported_at=datetime('now'),
                last_error=excluded.last_error
        """, (
            team_id,
            league_id,
            season,
            status,
            players_count,
            last_error
        ))
        self.conexao.commit()

    def is_team_imported(self, team_id, league_id, season):

        self.cursor.execute("""
            SELECT status
            FROM team_imports
            WHERE team_id = ?
            AND league_id = ?
            AND season = ?
        """, (team_id, league_id, season))

        result = self.cursor.fetchone()

        return result is not None and result[0] == "success"
    
    def close(self):
        self.conexao.close()

