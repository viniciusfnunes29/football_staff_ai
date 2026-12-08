
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent

ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE, override=True)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

print("Arquivo .env encontrado:", ENV_FILE.exists())
print("Token carregado:", bool(TOKEN))


def main():
    if not TOKEN:
        print("Token do Telegram não encontrado no .env")
        return

    url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"

    try:
        response = requests.get(url, timeout=20)
        response.raise_for_status()

        data = response.json()

        if not data.get("ok"):
            print("Erro retornado pelo Telegram.")
            return

        updates = data.get("result", [])

        if not updates:
            print("Nenhuma mensagem encontrada.")
            print("Envie uma mensagem ao seu bot e tente novamente.")
            return

        encontrados = set()

        for update in updates:
            mensagem = (
                update.get("message")
                or update.get("edited_message")
                or update.get("channel_post")
            )

            if not mensagem:
                continue

            chat = mensagem.get("chat", {})

            chat_id = chat.get("id")
            chat_type = chat.get("type")
            nome = chat.get("first_name", chat.get("title", "Chat"))

            if chat_id is not None:
                encontrados.add((chat_id, chat_type, nome))

        if not encontrados:
            print("Nenhum chat identificado nas mensagens.")
            return

        for chat_id, chat_type, nome in encontrados:
            print(f"Nome: {nome}")
            print(f"Tipo: {chat_type}")
            print(f"Chat ID: {chat_id}")
            print("-" * 30)

    except requests.RequestException as error:
        print(f"Erro na comunicação com Telegram: {type(error).__name__}.")


if __name__ == "__main__":
    from dotenv import dotenv_values

    config = dotenv_values(ENV_FILE)

    print(
        "Variáveis Telegram encontradas:",
        [key for key in config if "TELEGRAM" in key.upper()]
    )

    print(
        "Token preenchido:",
        bool(config.get("TELEGRAM_BOT_TOKEN"))
    )
    main()

