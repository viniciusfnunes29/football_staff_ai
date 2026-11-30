
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.tools.google_calendar import criar_evento


# Agenda o teste para amanhã, às 14h.
agora = datetime.now(ZoneInfo("America/Bahia"))

inicio = (agora + timedelta(days=1)).replace(
    hour=14,
    minute=0,
    second=0,
    microsecond=0
)

fim = inicio + timedelta(hours=1)

resultado = criar_evento(
    titulo="TESTE - Football Staff AI (pode excluir)",
    data_inicio=inicio.strftime("%Y-%m-%d %H:%M"),
    data_fim=fim.strftime("%Y-%m-%d %H:%M"),
    descricao="Evento criado para testar a integração do Secretário com o Google Calendar."
)

print(resultado)
