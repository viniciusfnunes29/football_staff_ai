import unittest
from types import SimpleNamespace
from unittest.mock import patch

from agno.tools.function import Function

from app.database.player_database import (
    buscar_jogadores,
    consultar_jogador,
    formatar_jogador,
)


def jogador_exemplo(**overrides):
    jogador = {
        "player_id": 1,
        "name": "Jogador de teste",
        "team": "Equipe de teste",
        "position": "Midfielder",
        "age": 25,
        "nationality": "Brasil",
        "season": 2024,
        "league_id": 71,
        "appearances": 0,
        "starts": None,
        "minutes": None,
        "rating": None,
        "goals": 0,
        "assists": None,
        "shots_total": None,
        "shots_on": None,
        "passes_total": None,
        "passes_key": None,
        "passes_accuracy": None,
        "tackles_total": 0,
        "tackles_interceptions": None,
        "duels_total": None,
        "duels_won": None,
        "dribbles_attempts": None,
        "dribbles_success": None,
    }
    jogador.update(overrides)
    return jogador


class PlayerDatabaseTests(unittest.TestCase):
    def test_missing_statistics_stay_missing_and_zero_stays_zero(self):
        resultado = formatar_jogador(jogador_exemplo())

        self.assertIn("Partidas: 0", resultado)
        self.assertIn("Desarmes: 0", resultado)
        self.assertIn("Minutos: Não disponível", resultado)
        self.assertIn("Nota média: Não disponível", resultado)
        self.assertNotIn("Minutos: 0", resultado)

    def test_volante_filter_discloses_generic_midfielder_category(self):
        with patch(
            "app.database.player_database.executar_consulta",
            return_value=[jogador_exemplo()],
        ) as consulta:
            resultado = buscar_jogadores(posicao="volante", limite=1)

        parametros = consulta.call_args.args[1]
        self.assertEqual(parametros[:2], (2024, 71))
        self.assertIn("Posição registrada: Midfielder", resultado)
        self.assertIn("não identificam quais jogadores", resultado)
        self.assertNotIn("Posição: volante", resultado)

    def test_demo_scope_overrides_model_season_and_competition(self):
        context = SimpleNamespace(
            dependencies={
                "football_scope": {
                    "season": 2024,
                    "league_id": 71,
                }
            }
        )

        with patch(
            "app.database.player_database.executar_consulta",
            return_value=[],
        ) as consulta:
            buscar_jogadores(
                temporada=2022,
                liga_id=71,
                run_context=context,
            )

        self.assertEqual(consulta.call_args.args[1][:2], (2024, 71))

        with patch(
            "app.database.player_database.executar_consulta",
            return_value=[],
        ) as consulta:
            consultar_jogador(
                "Jogador de teste",
                temporada=2022,
                liga_id=71,
                run_context=context,
            )

        self.assertEqual(consulta.call_args.args[1][1:], (2024, 71))

    def test_run_context_is_not_an_llm_tool_parameter(self):
        for tool in (buscar_jogadores, consultar_jogador):
            schema = Function.from_callable(tool).parameters
            self.assertNotIn("run_context", schema["properties"])

    def test_agno_tool_accepts_null_optional_filters(self):
        tool = Function.from_callable(buscar_jogadores)

        with patch(
            "app.database.player_database.executar_consulta",
            return_value=[],
        ) as consulta:
            resultado = tool.entrypoint(
                posicao="Midfielder",
                idade_minima=None,
                idade_maxima=None,
                equipe=None,
                temporada=None,
                liga_id=None,
                minutos_minimos=None,
                nome=None,
                limite=None,
            )

        self.assertIn("Nenhum jogador encontrado", resultado)
        self.assertEqual(consulta.call_args.args[1][:3], (2024, 71, 0))


if __name__ == "__main__":
    unittest.main()
