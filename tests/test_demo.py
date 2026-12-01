import unittest
from types import SimpleNamespace
from unittest.mock import call, patch

from app.agents import demo


SCOUT_DATA = (
    "Jogadores encontrados: 2\n"
    "Competição ID: 71 | Temporada: 2024\n"
    "Jogador: Jogador A\n"
    "Equipe: Bahia\n"
    "Posição registrada: Attacker\n"
    "Idade: 27\n"
    "Minutos: 1200\n"
    "Nota média: 7.1\n"
    "Gols: 10\n"
    "Assistências: 4\n"
    "Finalizações: 30\n"
    "Finalizações no alvo: 15\n"
    "Passes-chave: 12\n"
    "Desarmes: 20\n"
    "Interceptações: 8\n"
    "Duelos ganhos: 40\n"
    "Dribles certos: 18\n"
    "Jogador: Jogador B\n"
    "Equipe: Bahia\n"
    "Posição registrada: Attacker\n"
    "Idade: 29\n"
    "Minutos: 900\n"
    "Nota média: 6.9\n"
    "Gols: 8\n"
    "Assistências: 3\n"
    "Finalizações: 25\n"
    "Finalizações no alvo: 11\n"
    "Passes-chave: Não disponível\n"
    "Desarmes: 15\n"
    "Interceptações: 5\n"
    "Duelos ganhos: 30\n"
    "Dribles certos: 12"
)


def registro_consulta(nome, idade, minutos, rating, gols, assistencias,
                      finalizacoes, finalizacoes_no_alvo, passes_chave,
                      desarmes, interceptacoes, duelos, dribles):
    return (
        f"Registros encontrados para: {nome}\n"
        "Competição ID: 71 | Temporada: 2024\n"
        f"Jogador: {nome}\n"
        "Equipe: Bahia\n"
        "Posição registrada: Attacker\n"
        f"Idade: {idade}\n"
        f"Minutos: {minutos}\n"
        f"Nota média: {rating}\n"
        f"Gols: {gols}\n"
        f"Assistências: {assistencias}\n"
        f"Finalizações: {finalizacoes}\n"
        f"Finalizações no alvo: {finalizacoes_no_alvo}\n"
        f"Passes-chave: {passes_chave}\n"
        f"Desarmes: {desarmes}\n"
        f"Interceptações: {interceptacoes}\n"
        f"Duelos ganhos: {duelos}\n"
        f"Dribles certos: {dribles}"
    )


class IntegratedDemoTests(unittest.TestCase):
    def test_scout_list_is_validated_and_analyst_selects_a_listed_player(self):
        documents = [
            SimpleNamespace(name="Método", content="Critérios de avaliação.")
        ]
        with patch(
            "app.agents.demo.buscar_jogadores",
            return_value=SCOUT_DATA,
        ) as search_players, patch(
            "app.agents.demo.consultar_jogador",
            side_effect=[
                registro_consulta(
                    "Jogador A", 27, 1200, 7.1, 10, 4, 30, 15, 12, 20, 8, 40, 18
                ),
                registro_consulta(
                    "Jogador B", 29, 900, 6.9, 8, 3, 25, 11,
                    "Não disponível", 15, 5, 30, 12,
                ),
            ],
        ) as get_player, patch(
            "app.agents.demo.knowledge.search",
            return_value=documents,
        ) as search_knowledge, patch(
            "app.agents.demo._executar_agente",
            side_effect=[
                "CANDIDATOS: Jogador A | Jogador B",
                "SELECIONADO: Jogador B",
            ],
        ) as run_agent:
            result = demo.executar_fluxo_demonstracao(
                "staff_bahia",
                "football-staff-demonstracao-v2",
                "atacante",
            )

        search_players.assert_called_once_with(
            posicao="atacante",
            temporada=2024,
            liga_id=71,
            limite=3,
        )
        self.assertEqual(
            get_player.call_args_list,
            [
                call("Jogador A", temporada=2024, liga_id=71),
                call("Jogador B", temporada=2024, liga_id=71),
            ],
        )
        self.assertEqual(search_knowledge.call_count, 2)
        self.assertEqual(
            [entry.args[3] for entry in run_agent.call_args_list],
            [
                "football-staff-demonstracao-v2-scout",
                "football-staff-demonstracao-v2-analista",
            ],
        )
        self.assertEqual(result.candidato_selecionado, "Jogador B")
        self.assertIn("não necessariamente identifica a função tática", result.relatorio)
        self.assertIn("Jogador A", result.relatorio)
        self.assertIn("Jogador B", result.relatorio)
        self.assertIn("Gols: 8", result.fatos_selecionado)
        self.assertIn("Passes-chave: Não disponível", result.fatos_selecionado)

    def test_invalid_scout_list_stops_before_analyst_selection(self):
        with patch(
            "app.agents.demo.buscar_jogadores",
            return_value=SCOUT_DATA,
        ), patch(
            "app.agents.demo.knowledge.search",
            return_value=[SimpleNamespace(name="Método", content="Critérios.")],
        ), patch(
            "app.agents.demo._executar_agente",
            return_value="CANDIDATOS: Jogador inventado",
        ) as run_agent:
            with self.assertRaisesRegex(RuntimeError, "divergiu"):
                demo.executar_fluxo_demonstracao(
                    "staff_bahia",
                    "football-staff-demonstracao-v2",
                    "atacante",
                )

        self.assertEqual(run_agent.call_count, 1)

    def test_analyst_selection_outside_scout_list_is_rejected(self):
        documents = [
            SimpleNamespace(name="Método", content="Critérios de avaliação.")
        ]
        with patch(
            "app.agents.demo.buscar_jogadores",
            return_value=SCOUT_DATA,
        ), patch(
            "app.agents.demo.consultar_jogador",
            side_effect=[
                registro_consulta(
                    "Jogador A", 27, 1200, 7.1, 10, 4, 30, 15, 12, 20, 8, 40, 18
                ),
                registro_consulta(
                    "Jogador B", 29, 900, 6.9, 8, 3, 25, 11,
                    "Não disponível", 15, 5, 30, 12,
                ),
            ],
        ), patch(
            "app.agents.demo.knowledge.search",
            return_value=documents,
        ), patch(
            "app.agents.demo._executar_agente",
            side_effect=[
                "CANDIDATOS: Jogador A | Jogador B",
                "SELECIONADO: Jogador inventado",
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "fora da lista"):
                demo.executar_fluxo_demonstracao(
                    "staff_bahia",
                    "football-staff-demonstracao-v2",
                    "atacante",
                )

    def test_analyst_can_select_any_exact_candidate_from_shortlist(self):
        documents = [
            SimpleNamespace(name="Método", content="Critérios de avaliação.")
        ]
        with patch(
            "app.agents.demo.buscar_jogadores",
            return_value=SCOUT_DATA,
        ), patch(
            "app.agents.demo.consultar_jogador",
            side_effect=[
                registro_consulta(
                    "Jogador A", 27, 1200, 7.1, 10, 4, 30, 15, 12, 20, 8, 40, 18
                ),
                registro_consulta(
                    "Jogador B", 29, 900, 6.9, 8, 3, 25, 11,
                    "Não disponível", 15, 5, 30, 12,
                ),
            ],
        ), patch(
            "app.agents.demo.knowledge.search",
            return_value=documents,
        ), patch(
            "app.agents.demo._executar_agente",
            side_effect=[
                "CANDIDATOS: Jogador A | Jogador B",
                "SELECIONADO: Jogador B",
            ],
        ):
            result = demo.executar_fluxo_demonstracao(
                "staff_bahia",
                "football-staff-demonstracao-v2",
                "atacante",
            )

        self.assertEqual(result.candidato_selecionado, "Jogador B")

    def test_event_requires_future_time_and_uses_calendar_tool(self):
        result = demo.ResultadoDemonstracao(
            posicao_alvo="atacante",
            categoria_api="attacker",
            league_id=71,
            season=2024,
            candidato_selecionado="Jogador B",
            motivo_selecao="Dados ofensivos disponíveis.",
            relatorio="Relatório",
            fatos_candidatos="Jogador A\nJogador B",
            fatos_selecionado="Jogador: Jogador B",
        )
        with patch(
            "app.agents.demo.criar_evento",
            return_value="Reunião criada com sucesso!",
        ) as create_event:
            response = demo.agendar_reuniao_da_demonstracao(
                result,
                "2099-12-01 14:00",
                duracao_minutos=90,
            )

        self.assertEqual(response, "Reunião criada com sucesso!")
        create_event.assert_called_once()
        args = create_event.call_args.kwargs
        self.assertEqual(args["titulo"], "Reunião técnica: avaliar Jogador B para atacante")
        self.assertEqual(args["data_inicio"], "2099-12-01 14:00")
        self.assertEqual(args["data_fim"], "2099-12-01 15:30")
        self.assertIn("Jogador selecionado pelo Analista: Jogador B", args["descricao"])

    def test_past_meeting_time_does_not_call_calendar(self):
        result = demo.ResultadoDemonstracao(
            posicao_alvo="atacante",
            categoria_api="attacker",
            league_id=71,
            season=2024,
            candidato_selecionado="Jogador B",
            motivo_selecao="Dados ofensivos disponíveis.",
            relatorio="Relatório",
            fatos_candidatos="Jogador A\nJogador B",
            fatos_selecionado="Jogador: Jogador B",
        )
        with patch("app.agents.demo.criar_evento") as create_event:
            with self.assertRaisesRegex(ValueError, "data futura"):
                demo.agendar_reuniao_da_demonstracao(
                    result,
                    "2000-01-01 14:00",
                )

        create_event.assert_not_called()


if __name__ == "__main__":
    unittest.main()
