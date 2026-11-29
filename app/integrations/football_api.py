
import os, time
import requests
from dotenv import load_dotenv

load_dotenv()


class FootballAPI:

    def __init__(self):
        self.api_key = os.getenv("API_FOOTBALL_KEY")

        if not self.api_key:
            raise ValueError(
                "API_FOOTBALL_KEY não encontrada no .env"
            )

        self.base_url = os.getenv("URL_API_FOOTBALL")

        self.headers = {
            "x-apisports-key": self.api_key
        }

    def get_teams_by_league(self, league_id, season):

        response = requests.get(
            f"{self.base_url}/teams",
            headers=self.headers,
            params={
                "league": league_id,
                "season": season
            },
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        if data["errors"]:
            raise Exception(f"API Error: {data['errors']}")

        teams = []

        for item in data["response"]:

            team = item["team"]

            teams.append({
                "id": team["id"],
                "name": team["name"]
            })

        return teams

    
    def get_all_league_players(self, league_id, season):

        all_players = []
        time.sleep(7)

        teams = self.get_teams_by_league(league_id, season)

        for team in teams:

            team_id = team["id"]
            team_name = team["name"]

            print(f"Buscando jogadores do {team_name}")

            players_team = self.get_players(
                team_id,
                league_id,
                season
            )

            if not players_team:
                continue

            for player in players_team:

                player_info = player.copy()

                player_info["team_id"] = team_id
                player_info["team_name"] = team_name
                player_info["league_id"] = league_id
                player_info["season"] = season

                all_players.append(player_info)

        return all_players


    def get_team_info(self, team_name):

        response = requests.get(
            f"{self.base_url}/teams",
            headers=self.headers,
            params={
                "name": team_name,
                "country": "Brazil"
            },
            timeout=30
        )

        # Diagnóstico de erros HTTP
        if not response.ok:
            print("Status HTTP:", response.status_code)
            print("Resposta da API:", response.text)

        response.raise_for_status()

        data = response.json()

        if data["errors"]:
            raise Exception(f"API Error: {data['errors']}")

        if not data["response"]:
            return None

        teams = []

        for item in data["response"]:

            team = item["team"]
            venue = item["venue"]

            team_info = {
                "id": team["id"],
                "name": team["name"],
                "country": team["country"],
                "founded": team["founded"],
                "logo": team["logo"],
                "venue": venue["name"],
                "city": venue["city"],
                "capacity": venue["capacity"]
            }

            teams.append(team_info)

        return teams
            
    def get_players(self, team_id, league_id, season):

        players = []

        page = 1
        total_pages = 1

        while page <= total_pages:

            params = {
                "team": team_id,
                "league": league_id,
                "season": season,
                "page": page
            }

            response = requests.get(
                f"{self.base_url}/players",
                headers=self.headers,
                params=params,
                timeout=30
            )

            if not response.ok:
                print("Status HTTP:", response.status_code)
                print("Resposta da API:", response.text)

            response.raise_for_status()

            data = response.json()

            if data["errors"]:
                raise Exception(f"API Error: {data['errors']}")

            if not data["response"]:
                break

            # Descobre o número total de páginas
            total_pages = data["paging"]["total"]

            print(f"Página {page} de {total_pages}")

            for item in data["response"]:

                player = item["player"]

                statistics_list = item.get("statistics") or []

                if not statistics_list:
                    continue

                statistics = statistics_list[0]

                player_info = {
                    "id": player["id"],
                    "name": player["name"],
                    "age": player["age"],
                    "nationality": player["nationality"],
                    "position": statistics["games"]["position"],
                    "appearances": statistics["games"]["appearences"],
                    "goals": statistics["goals"]["total"],
                    "assists": statistics["goals"]["assists"],
                    "yellow_cards": statistics["cards"]["yellow"],
                    "red_cards": statistics["cards"]["red"]
                }

                players.append(player_info)

            page += 1

        return players

 

