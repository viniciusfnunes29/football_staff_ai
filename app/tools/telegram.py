
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


# CONFIGURAÇÕES ================================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


# ENVIO DE MENSAGENS ===========================================

def enviar_mensagem_telegram(mensagem: str) -> str:
    """
    Envia uma mensagem para a comissão técnica pelo Telegram.

    Args:
        mensagem: Texto que será enviado pelo bot.

    Returns:
        Confirmação do envio ou descrição do erro.
    """

    if not TOKEN:
        return "Erro: token do Telegram não configurado."

    if not CHAT_ID:
        return "Erro: chat_id do Telegram não configurado."

    if not mensagem.strip():
        return "Erro: a mensagem não pode estar vazia."

    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    payload = {
        "chat_id": CHAT_ID,
        "text": mensagem
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=20
        )

        data = response.json()

        if not data.get("ok"):
            return (
                "Erro ao enviar mensagem: "
                f"{data.get('description', 'Erro desconhecido.')}"
            )

        message_id = data["result"]["message_id"]

        return (
            "Mensagem enviada com sucesso pelo Telegram! "
            f"ID da mensagem: {message_id}"
        )

    except requests.RequestException as error:
        return f"Erro de comunicação com Telegram: {error}"

    except ValueError:
        return "Erro: resposta inválida recebida do Telegram."
