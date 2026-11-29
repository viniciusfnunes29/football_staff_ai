
import os
import requests

from dotenv import load_dotenv

from app.integrations.football_api import FootballAPI
from app.database.database import Database


def main():

    load_dotenv()

    league_id = int(os.getenv("FOOTBALL_LEAGUE_ID"))
    season = int(os.getenv("FOOTBALL_SEASON"))

    football_api = FootballAPI()
    db = Database()

    # Temporariamente, vamos testar somente o Bahia.
    # Quando tudo funcionar, altere para False.
    ONLY_BAHIA = True

    try:

        # 1. Buscar os clubes da competição
        teams = football_api.get_teams_by_league(
            league_id,
            season
        )

        if ONLY_BAHIA:
            teams = [team for team in teams if team["id"] == 118]

        print(f"Clubes encontrados: {len(teams)}")

        # 2. Percorrer os clubes
        for team in teams:

            team_id = team["id"]
            team_name = team["name"]

            print(f"\nProcessando: {team_name}")

            # 3. Verificar se já foi importado
            if db.is_team_imported(team_id, league_id, season):
                print("Clube já importado. Pulando...")
                continue

            try:

                # 4. Cadastrar/atualizar o clube
                team_data = {
                    "id": team_id,
                    "name": team_name,
                    "country": team.get("country") or "Brazil",
                    "founded": team.get("founded"),
                    "venue": team.get("venue"),
                    "city": team.get("city"),
                    "capacity": team.get("capacity")
                }

                db.insert_team(team_data)

                # 5. Buscar jogadores desse clube
                players = football_api.get_players(
                    team_id,
                    league_id,
                    season
                )

                if players is None:
                    players = []

                # 6. Inserir jogadores e estatísticas
                for player in players:

                    db.insert_player(player)

                    stats_data = player.copy()

                    stats_data.update({
                        "team_id": team_id,
                        "league_id": league_id,
                        "season": season
                    })

                    db.insert_player_statistics(stats_data)

                # 7. Registrar importação concluída
                db.mark_team_import_status(
                    team_id,
                    league_id,
                    season,
                    "success",
                    len(players)
                )

                print(
                    f"{team_name}: {len(players)} jogadores importados."
                )

            except requests.exceptions.HTTPError as e:

                status_code = e.response.status_code if e.response is not None else None

                print(f"Erro HTTP ao importar {team_name}: {e}")

                db.mark_team_import_status(
                    team_id,
                    league_id,
                    season,
                    "error",
                    last_error=str(e)
                )

                # Se atingiu o limite por minuto,
                # não adianta continuar consultando a API.
                if status_code == 429:
                    print("Limite da API atingido. Interrompendo importação.")
                    break

            except Exception as e:

                print(f"Erro ao importar {team_name}: {e}")

                db.mark_team_import_status(
                    team_id,
                    league_id,
                    season,
                    "error",
                    last_error=str(e)
                )

    finally:
        db.close()


if __name__ == "__main__":
    main()
