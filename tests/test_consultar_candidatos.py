"""Consulta em lote dos candidatos, com SQLite temporário e schema real do Agno."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agno.tools.function import Function

from app.database.database import Database
from app.database.player_database import consultar_candidatos


class ConsultarCandidatosTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db_path = Path(pasta.name) / "players.db"
        with patch("app.database.database.DB_PATH", self.db_path):
            self.db = Database()
        self.addCleanup(self.db.close)
        caminho = patch("app.database.player_database.DB_PATH", self.db_path)
        caminho.start()
        self.addCleanup(caminho.stop)

        for team_id, nome in ((1, "Clube A"), (2, "Clube B"), (3, "Clube C")):
            self.db.insert_team({"id": team_id, "name": nome, "country": "Brazil"})
        for player_id, nome in (
            (1, "R. Garro"), (2, "Alan Patrick"), (3, "G. de Arrascaeta"),
            (4, "Wesley"), (5, "Wesley"), (6, "Éverton Ribeiro"),
            (7, "R. Garro Junior"),
        ):
            self.db.insert_player({"id": player_id, "name": nome, "age": 25})
            self.add_stats(player_id, 1)
        self.add_stats(1, 2, season=2023, minutes=9999)
        self.add_stats(1, 3, league_id=39, minutes=8888)
        self.add_stats(4, 2, minutes=700)

    def add_stats(self, player_id, team_id, **alteracoes):
        dados = {
            "id": player_id, "team_id": team_id, "league_id": 71,
            "season": 2024, "position": "Midfielder", "minutes": 1200,
            "rating": 7.1, "goals": 0,
        }
        dados.update(alteracoes)
        self.db.insert_player_statistics(dados)

    def test_real_tool_schema_and_batch_query(self):
        ferramenta = Function.from_callable(consultar_candidatos)
        schema = ferramenta.parameters
        self.assertEqual(set(schema["properties"]), {"nomes", "temporada", "liga_id"})
        self.assertEqual(set(schema["required"]), {"nomes", "temporada", "liga_id"})
        self.assertEqual(schema["properties"]["nomes"]["type"], "array")
        resultado = ferramenta.entrypoint(
            nomes=["R. Garro", "Alan Patrick", "G. de Arrascaeta"],
            temporada=2024, liga_id=71,
        )
        self.assertEqual(resultado.count("\nJogador:"), 3)
        for nome in ("R. Garro", "Alan Patrick", "G. de Arrascaeta"):
            self.assertIn(f"Jogador: {nome}\n", resultado)
        self.assertNotIn("R. Garro Junior", resultado)
        self.assertIn("Gols: 0", resultado)
        self.assertIn("Assistências: Não disponível", resultado)

    def test_schema_objects_and_wrong_container_are_rejected_before_sql(self):
        ferramenta = Function.from_callable(consultar_candidatos)
        invalidos = (
            {"nomes": "R. Garro"},
            {"nomes": {"type": "array"}},
            {"nomes": [{"type": "string"}]},
            {"temporada": {"type": "integer"}},
            {"liga_id": {"type": "integer"}},
            {"temporada": True}, {"liga_id": False},
            {"temporada": 2024.0}, {"liga_id": "71"},
            {"temporada": None},
        )
        with patch("app.database.player_database.executar_consulta") as consultar:
            for mudanca in invalidos:
                with self.subTest(mudanca=mudanca), self.assertRaises(ValueError):
                    ferramenta.entrypoint(**{
                        "nomes": ["R. Garro"], "temporada": 2024, "liga_id": 71,
                        **mudanca,
                    })
            consultar.assert_not_called()

    def test_empty_excessive_and_nontext_names_are_rejected_before_sql(self):
        with patch("app.database.player_database.executar_consulta") as consultar:
            for nomes in ([], ["x"] * 6, [""], ["  "], [1], [True], [None]):
                with self.subTest(nomes=nomes), self.assertRaises(ValueError):
                    consultar_candidatos(nomes, 2024, 71)
            for temporada, liga_id in ((True, 71), (2024, False), (2024.5, 71), (0, 71), (2024, -1)):
                with self.subTest(temporada=temporada, liga_id=liga_id), self.assertRaises(ValueError):
                    consultar_candidatos(["R. Garro"], temporada, liga_id)
            consultar.assert_not_called()

    def test_accents_case_and_repeated_names_do_not_duplicate_records(self):
        resultado = consultar_candidatos(
            [" EVERton RIBEIRO ", "Éverton Ribeiro"], 2024, 71,
        )
        self.assertEqual(resultado.count("Jogador: Éverton Ribeiro"), 1)
        self.assertIn("ID: 6\n", resultado)

    def test_missing_names_and_exact_matching_are_explicit(self):
        resultado = consultar_candidatos(
            ["R. Garro", "Garro", "Ausente", "' OR 1=1 --"], 2024, 71,
        )
        self.assertEqual(resultado.count("\nJogador:"), 1)
        for nome in ("Garro", "Ausente", "' OR 1=1 --"):
            self.assertIn(f"Não encontrado: {nome},", resultado)

    def test_scope_is_preserved_without_falling_back(self):
        atual = consultar_candidatos(["R. Garro"], 2024, 71)
        self.assertIn("Equipe: Clube A", atual)
        self.assertNotIn("9999", atual)
        self.assertNotIn("8888", atual)
        anterior = consultar_candidatos(["R. Garro"], 2023, 71)
        self.assertIn("Minutos: 9999", anterior)
        outra_liga = consultar_candidatos(["R. Garro"], 2024, 39)
        self.assertIn("Minutos: 8888", outra_liga)
        ausente = consultar_candidatos(["R. Garro"], 2025, 71)
        self.assertIn("Não encontrado: R. Garro", ausente)
        self.assertNotIn("\nJogador:", ausente)

    def test_application_scope_is_authoritative_and_strict(self):
        contexto = SimpleNamespace(dependencies={
            "football_scope": {"season": 2024, "league_id": 71},
        })
        resultado = consultar_candidatos(["R. Garro"], 2023, 39, run_context=contexto)
        self.assertIn("Competição ID: 71 | Temporada: 2024", resultado)
        self.assertIn("Equipe: Clube A", resultado)
        with patch("app.database.player_database.executar_consulta") as consultar:
            for valor in (True, 2024.5, "2024", None):
                contexto.dependencies["football_scope"]["season"] = valor
                with self.subTest(valor=valor), self.assertRaises(ValueError):
                    consultar_candidatos(["R. Garro"], 2024, 71, run_context=contexto)
            consultar.assert_not_called()

    def test_homonyms_and_team_passages_are_not_merged(self):
        resultado = consultar_candidatos(["Wesley"], 2024, 71)
        self.assertIn("Ambiguidade para Wesley: IDs 4, 5", resultado)
        self.assertEqual(resultado.count("Jogador: Wesley"), 3)
        self.assertEqual(resultado.count("ID: 4\n"), 2)
        self.assertEqual(resultado.count("ID: 5\n"), 1)
        self.assertIn("Equipe: Clube B", resultado)
        self.assertIn("Minutos: 700", resultado)
        self.assertNotIn("Minutos: 1900", resultado)

    def test_database_errors_propagate_as_tool_failures(self):
        ferramenta = Function.from_callable(consultar_candidatos)
        for erro in (sqlite3.OperationalError("falha de teste"), FileNotFoundError("banco ausente")):
            with self.subTest(erro=type(erro)), patch(
                "app.database.player_database.executar_consulta", side_effect=erro,
            ), self.assertRaises(type(erro)):
                ferramenta.entrypoint(nomes=["R. Garro"], temporada=2024, liga_id=71)


if __name__ == "__main__":
    unittest.main()
