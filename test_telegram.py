
from app.tools.telegram import enviar_mensagem_telegram


resultado = enviar_mensagem_telegram(
    """
    ⚽ FOOTBALL STAFF AI

    Olá! Aqui é o Secretário da comissão técnica.

    A integração com o Telegram foi estabelecida com sucesso!
    """
)

print(resultado)
