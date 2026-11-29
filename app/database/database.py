
import sqlite3
from pathlib import Path
from app.integrations.football_api import FootballAPI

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
                nationality TEXT,
                photo TEXT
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
                goals INTEGER,
                assists INTEGER,
                yellow_cards INTEGER,
                red_cards INTEGER,

                PRIMARY KEY (player_id, team_id, league_id, season),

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

        self.conexao.commit()

    def insert_team(self, team_data):
        self.cursor.execute("""
            INSERT INTO teams (team_id, name, country, founded, venue, city, capacity)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(team_id) DO UPDATE SET
                name=excluded.name,
                country=excluded.country,
                founded=excluded.founded,
                venue=excluded.venue,
                city=excluded.city,
                capacity=excluded.capacity
        """, (
            team_data["id"],
            team_data["name"],
            team_data["country"],
            team_data.get("founded"),
            team_data.get("venue"),
            team_data.get("city"),
            team_data.get("capacity")
        ))
        self.conexao.commit()
    def insert_player(self, player_data):
        self.cursor.execute("""
            INSERT INTO players (player_id, name, nationality, photo)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(player_id) DO UPDATE SET
                name=excluded.name,
                nationality=excluded.nationality,
                photo=excluded.photo
        """, (
            player_data["id"],
            player_data["name"],
            player_data.get("nationality"),
            player_data.get("photo")
        ))
        self.conexao.commit()

    def insert_player_statistics(self, stats_data):

        self.cursor.execute("""
            INSERT INTO player_statistics (
                player_id, team_id, league_id, season,
                age, position, appearances, goals,
                assists, yellow_cards, red_cards
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(player_id, team_id, league_id, season)
            DO UPDATE SET
                age = excluded.age,
                position = excluded.position,
                appearances = excluded.appearances,
                goals = excluded.goals,
                assists = excluded.assists,
                yellow_cards = excluded.yellow_cards,
                red_cards = excluded.red_cards
        """, (
            stats_data["id"],
            stats_data["team_id"],
            stats_data["league_id"],
            stats_data["season"],
            stats_data.get("age"),
            stats_data.get("position"),
            stats_data.get("appearances"),
            stats_data.get("goals"),
            stats_data.get("assists"),
            stats_data.get("yellow_cards"),
            stats_data.get("red_cards")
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

