"""Regressões da demonstração com consultas reais em SQLite temporário."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.database.database import Database
from app.database.player_database import (
    buscar_candidatos_demo,
    buscar_jogadores,
    consultar_jogador,
)


class DemoDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db_path = Path(self.temp_dir.name) / "players.db"
        with patch("app.database.database.DB_PATH", self.db_path):
            self.db = Database()
        self.addCleanup(self.db.close)
        database_path = patch("app.database.player_database.DB_PATH", self.db_path)
        database_path.start()
        self.addCleanup(database_path.stop)

        for team_id, name in ((1, "Sao Paulo"), (2, "Clube B"), (3, "Clube C")):
            self.db.insert_team({"id": team_id, "name": name, "country": "Brazil"})
        for player_id, name in (
            (1, "Renê"), (2, "Wesley"), (3, "Wesley"),
            (4, "Amostra pequena"), (5, "Éverton Ribeiro"),
            (6, "Sem estatísticas"), (7, "Outro escopo"),
        ):
            self.db.insert_player({"id": player_id, "name": name, "age": 25})

        self.add_stats(1, 2, 1041, 7.43, goals=10)
        self.add_stats(1, 1, 1045, 7.43, goals=3)
        self.add_stats(2, 2, 1200, 7.2)
        self.add_stats(3, 3, 1000, 7.1)
        self.add_stats(4, 2, 90, 9.0)
        self.add_stats(5, 1, 1800, 7.4, position="Midfielder")
        self.add_stats(6, 3, None, None)
        self.add_stats(7, 3, 3000, 10.0, season=2023)
        self.add_stats(7, 3, 3000, 10.0, league_id=39)

    def add_stats(self, player_id, team_id, minutes, rating, **overrides):
        stats = {
            "id": player_id,
            "team_id": team_id,
            "league_id": 71,
            "season": 2024,
            "position": "Defender",
            "minutes": minutes,
            "rating": rating,
        }
        stats.update(overrides)
        self.db.insert_player_statistics(stats)

    def test_unique_players_are_selected_before_limit_without_merging_names(self):
        candidatos = buscar_candidatos_demo("zagueiro")

        self.assertEqual([p["player_id"] for p in candidatos], [1, 2, 3])
        self.assertEqual([p["name"] for p in candidatos], ["Renê", "Wesley", "Wesley"])
        self.assertEqual(candidatos[0]["team_id"], 1)
        self.assertEqual(candidatos[0]["minutes"], 1045)
        self.assertEqual(candidatos[0]["goals"], 3)
        self.assertEqual(candidatos[0]["team"], "Sao Paulo")
        self.assertEqual(candidatos[0]["season"], 2024)
        self.assertEqual(candidatos[0]["league_id"], 71)

    def test_default_minutes_exclude_short_and_unknown_samples(self):
        candidatos = buscar_candidatos_demo("lateral", limite=30)
        ids = {p["player_id"] for p in candidatos}

        self.assertNotIn(4, ids)
        self.assertNotIn(6, ids)
        self.assertTrue(all(p["minutes"] >= 900 for p in candidatos))

    def test_zero_threshold_preserves_missing_values(self):
        candidatos = buscar_candidatos_demo("defender", minutos_minimos=0, limite=30)

        self.assertEqual(candidatos[0]["player_id"], 4)
        sem_dados = next(p for p in candidatos if p["player_id"] == 6)
        self.assertIsNone(sem_dados["minutes"])
        self.assertIsNone(sem_dados["rating"])
        self.assertIsNone(sem_dados["tackles_interceptions"])

    def test_scope_does_not_fall_back_to_available_season_or_league(self):
        self.assertEqual(buscar_candidatos_demo("zagueiro", temporada=2025), [])
        candidatos = buscar_candidatos_demo("zagueiro", temporada=2023)
        self.assertEqual([p["player_id"] for p in candidatos], [7])
        self.assertTrue(all(p["season"] == 2023 and p["league_id"] == 71 for p in candidatos))
        candidatos = buscar_candidatos_demo("zagueiro", liga_id=39)
        self.assertEqual([p["player_id"] for p in candidatos], [7])
        self.assertTrue(all(p["league_id"] == 39 for p in candidatos))

    def test_equal_passages_have_a_stable_tie_breaker(self):
        self.add_stats(1, 2, 1045, 7.43, goals=10)

        candidato = buscar_candidatos_demo("zagueiro")[0]

        self.assertEqual(candidato["team_id"], 1)
        self.assertEqual(candidato["goals"], 3)

    def test_accented_and_unaccented_names_find_the_same_player(self):
        for name in ("Éverton Ribeiro", "Everton Ribeiro", "EVERTON RIBEIRO"):
            with self.subTest(name=name):
                resultado = consultar_jogador(name)
                self.assertIn("Jogador: Éverton Ribeiro", resultado)
                self.assertIn("ID: 5", resultado)

    def test_team_and_player_search_normalize_both_sides(self):
        resultado = buscar_jogadores(equipe="São Paulo", nome="ÉVERTON")

        self.assertIn("Jogadores encontrados: 1", resultado)
        self.assertIn("Jogador: Éverton Ribeiro", resultado)
        self.assertIn("Equipe: Sao Paulo", resultado)

    def test_invalid_filters_are_rejected_before_query(self):
        invalid = (
            {"minutos_minimos": -1}, {"minutos_minimos": 1.5},
            {"minutos_minimos": True}, {"limite": 0}, {"limite": 31},
            {"limite": "3"}, {"temporada": 0}, {"liga_id": -1},
            {"posicao": ""}, {"posicao": "posição inventada"},
        )
        with patch("app.database.player_database.executar_consulta") as query:
            for overrides in invalid:
                with self.subTest(filters=overrides), self.assertRaises(ValueError):
                    buscar_candidatos_demo(**{"posicao": "zagueiro", **overrides})
            query.assert_not_called()


if __name__ == "__main__":
    unittest.main()
