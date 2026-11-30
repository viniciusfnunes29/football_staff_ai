import os
import time
import requests

from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

class APIRateLimitError(Exception):
    pass

class FootballAPI:
    
    REQUEST_INTERVAL = 7
    MAX_FREE_PAGES = 3

    def __init__(self):
        self.last_request_at = None
        self.daily_remaining = None
        self.api_key = os.getenv("API_FOOTBALL_KEY")

        if not self.api_key:
            raise ValueError(
                "API_FOOTBALL_KEY não encontrada no .env"
            )

        self.base_url = os.getenv("URL_API_FOOTBALL")
        if not self.base_url:
            raise ValueError(
                "URL_API_FOOTBALL não encontrada no .env"
            )

        self.headers = {
            "x-apisports-key": self.api_key
        }

    def _request(self, endpoint, params):

        # Impede novas chamadas se a cota diária acabou.
        if self.daily_remaining is not None:
            if self.daily_remaining <= 0:
                raise APIRateLimitError(
                    "Cota diária da API esgotada."
                )

        # Controla o intervalo entre todas as requisições.
        if self.last_request_at is not None:

            elapsed = time.monotonic() - self.last_request_at

            wait = self.REQUEST_INTERVAL - elapsed

            if wait > 0:
                print(f"Aguardando {wait:.1f} segundos...")
                time.sleep(wait)

        self.last_request_at = time.monotonic()

        response = requests.get(
            f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}",
            headers=self.headers,
            params=params,
            timeout=30
        )

        # Captura os limites informados pela API.
        daily = response.headers.get(
            "x-ratelimit-requests-remaining"
        )

        minute = response.headers.get(
            "X-RateLimit-Remaining"
        )

        if daily is not None:
            self.daily_remaining = int(daily)

        print(
            f"Cota diária restante: {daily} | "
            f"Cota por minuto restante: {minute}"
        )

        if response.status_code == 429:
            raise APIRateLimitError(
                "Limite de requisições da API atingido."
            )

        response.raise_for_status()

        data = response.json()

        if data.get("errors"):

            error_message = str(data["errors"])

            if "ratelimit" in error_message.lower():
                raise APIRateLimitError(error_message)

            raise RuntimeError(
                f"Erro retornado pela API: {error_message}"
            )

        return data

    def get_teams_by_league(self, league_id, season):



        data = self._request(
            "teams",
            {
                "league": league_id,
                "season": season
            }
        )

        if data["errors"]:
            raise Exception(f"API Error: {data['errors']}")

        teams = []

        for item in data["response"]:

            team = item["team"]
            venue = item.get("venue") or {}

            teams.append({
                "id": team["id"],
                "name": team["name"],
                "country": team.get("country"),
                "logo": team.get("logo"),
                "founded": team.get("founded"),
                "venue": venue.get("name"),
                "city": venue.get("city"),
                "capacity": venue.get("capacity")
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

        def nested(mapping, *keys):
            value = mapping
            for key in keys:
                if not isinstance(value, dict):
                    return None
                value = value.get(key)
            return value

        while page <= total_pages:

            params = {
                "team": team_id,
                "league": league_id,
                "season": season,
                "page": page
            }

            data = self._request(
                "players",
                params
            )


            if data["errors"]:
                raise Exception(f"API Error: {data['errors']}")

            if not data["response"]:
                break

            # Descobre o número total de páginas
            total_pages = data["paging"].get("total") or 1
            total_pages = min(total_pages, self.MAX_FREE_PAGES)

            print(f"Página {page} de {total_pages}")

            for item in data["response"]:

                player = item["player"]

                statistics_list = item.get("statistics") or []

                if not statistics_list:
                    continue

                statistics = next(
                    (
                        stat
                        for stat in statistics_list
                        if stat.get("team", {}).get("id") == team_id
                        and stat.get("league", {}).get("id") == league_id
                        and stat.get("league", {}).get("season") == season
                    ),
                    statistics_list[0]
                )

                games = statistics.get("games") or {}
                goals = statistics.get("goals") or {}
                shots = statistics.get("shots") or {}
                passes = statistics.get("passes") or {}
                tackles = statistics.get("tackles") or {}
                duels = statistics.get("duels") or {}
                dribbles = statistics.get("dribbles") or {}
                fouls = statistics.get("fouls") or {}
                cards = statistics.get("cards") or {}
                penalties = statistics.get("penalty") or {}
                birth = player.get("birth") or {}

                player_info = {
                    "id": player["id"],
                    "name": player["name"],
                    "firstname": player.get("firstname"),
                    "lastname": player.get("lastname"),
                    "photo": player.get("photo"),
                    "age": player.get("age"),
                    "nationality": player.get("nationality"),
                    "birth_date": birth.get("date"),
                    "birth_place": birth.get("place"),
                    "birth_country": birth.get("country"),
                    "height": player.get("height"),
                    "weight": player.get("weight"),
                    "injured": 1 if player.get("injured") else 0,
                    "position": games.get("position"),
                    "appearances": games.get("appearences"),
                    "starts": games.get("lineups"),
                    "minutes": games.get("minutes"),
                    "rating": nested(statistics, "games", "rating"),
                    "goals": goals.get("total"),
                    "assists": goals.get("assists"),
                    "shots_total": shots.get("total"),
                    "shots_on": shots.get("on"),
                    "passes_total": passes.get("total"),
                    "passes_key": passes.get("key"),
                    "passes_accuracy": passes.get("accuracy"),
                    "tackles_total": tackles.get("total"),
                    "tackles_interceptions": tackles.get("interceptions"),
                    "duels_total": duels.get("total"),
                    "duels_won": duels.get("won"),
                    "dribbles_attempts": dribbles.get("attempts"),
                    "dribbles_success": dribbles.get("success"),
                    "fouls_drawn": fouls.get("drawn"),
                    "fouls_committed": fouls.get("committed"),
                    "yellow_cards": cards.get("yellow"),
                    "red_cards": cards.get("red"),
                    "penalties_won": penalties.get("won"),
                    "penalties_scored": penalties.get("scored"),
                    "penalties_missed": penalties.get("missed"),
                    "penalties_saved": penalties.get("saved")
                }

                players.append(player_info)

            page += 1

        return players

 

