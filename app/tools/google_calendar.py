
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from app.tools.telegram import enviar_mensagem_telegram


# CONFIGURAÇÕES ================================================

BASE_DIR = Path(__file__).resolve().parents[2]

CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events.owned"
]

TIMEZONE = "America/Bahia"
TELEGRAM_SUCCESS_PREFIX = (
    "Mensagem enviada com sucesso pelo Telegram! ID da mensagem:"
)


# AUTENTICAÇÃO ================================================

def get_calendar_service():
    credentials = None

    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE), SCOPES
        )

    if not credentials or not credentials.valid:

        if credentials and credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
            except RefreshError as error:
                autorizacao_invalida = any(
                    isinstance(detalhe, dict)
                    and detalhe.get("error") == "invalid_grant"
                    for detalhe in error.args
                )
                if not autorizacao_invalida:
                    raise

                # Só substitui o arquivo depois que o novo consentimento concluir.
                credentials = None
                print(
                    "Google Calendar: a autorização salva expirou ou foi revogada. "
                    "Conclua a nova autorização no navegador para continuar."
                )

        if not credentials or not credentials.valid:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    "Arquivo credentials.json não encontrado."
                )

            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE), SCOPES
            )

            credentials = flow.run_local_server(port=0, prompt="consent")

        TOKEN_FILE.write_text(
            credentials.to_json(),
            encoding="utf-8"
        )

    return build("calendar", "v3", credentials=credentials)


# CONVERSÃO DE DATAS ===========================================

def parse_datetime(value: str) -> datetime:
    """
    Converte uma data ISO para o fuso horário de Salvador.

    Aceita, por exemplo:
    2026-12-05 14:00
    2026-12-05T14:00:00
    """

    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(
            "Data inválida. Utilize o formato AAAA-MM-DD HH:MM."
        ) from error

    timezone = ZoneInfo(TIMEZONE)

    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone)
    else:
        date = date.astimezone(timezone)

    return date


def format_event_time(event: dict) -> str:
    start = event.get("start", {})

    value = start.get("dateTime", start.get("date", "Horário indisponível"))

    return value.replace("T", " ")[:16]


# LISTAR EVENTOS ===============================================

def listar_eventos(data_inicio: str, data_fim: str) -> str:
    """
    Lista os compromissos do calendário principal em um intervalo.

    Args:
        data_inicio: Início da consulta no formato AAAA-MM-DD HH:MM.
        data_fim: Fim da consulta no formato AAAA-MM-DD HH:MM.
    """

    try:
        inicio = parse_datetime(data_inicio)
        fim = parse_datetime(data_fim)

        if fim <= inicio:
            return "Erro: a data final precisa ser posterior à inicial."

        service = get_calendar_service()

        resultado = service.events().list(
            calendarId="primary",
            timeMin=inicio.isoformat(),
            timeMax=fim.isoformat(),
            maxResults=50,
            singleEvents=True,
            orderBy="startTime"
        ).execute()

        eventos = resultado.get("items", [])
        intervalo = (
            f"Intervalo consultado: {inicio.strftime('%Y-%m-%d %H:%M')} "
            f"até {fim.strftime('%Y-%m-%d %H:%M')} | Fuso: {TIMEZONE}"
        )

        if not eventos:
            return f"{intervalo}\nNenhum compromisso encontrado nesse período."

        resposta = [intervalo, "Compromissos encontrados:"]

        for evento in eventos:
            horario = format_event_time(evento)
            if evento.get("status") == "cancelled":
                situacao = "cancelado; não bloqueia o horário"
            elif evento.get("transparency") == "transparent":
                situacao = "transparente; não bloqueia o horário"
            else:
                situacao = "bloqueia o horário"

            resposta.append(
                f"- {horario} | {evento.get('summary', 'Sem título')} "
                f"| ID: {evento.get('id')} | {situacao}"
            )

        return "\n".join(resposta)

    except (ValueError, FileNotFoundError) as error:
        return f"Erro: {error}"

    except HttpError as error:
        status = getattr(error.resp, "status", "indisponível")
        return f"Erro na consulta ao Google Calendar: HTTP {status}."


# CRIAR EVENTO ================================================

def criar_evento(
    titulo: str,
    data_inicio: str,
    data_fim: str,
    descricao: str = ""
) -> str:
    """
    Cria uma reunião no calendário principal.

    Antes da criação, verifica se existem compromissos
    que ocupam o mesmo intervalo.

    Args:
        titulo: Nome da reunião.
        data_inicio: Início no formato AAAA-MM-DD HH:MM.
        data_fim: Fim no formato AAAA-MM-DD HH:MM.
        descricao: Descrição ou pauta da reunião.
    """

    try:
        if not titulo.strip():
            return "Erro: o título da reunião não pode ficar vazio."

        inicio = parse_datetime(data_inicio)
        fim = parse_datetime(data_fim)

        if inicio <= datetime.now(inicio.tzinfo):
            return "Erro: a reunião precisa ser marcada para uma data futura."

        if fim <= inicio:
            return "Erro: o término deve ser posterior ao início."

        service = get_calendar_service()

        # Verifica conflitos de horário
        resultado = service.events().list(
            calendarId="primary",
            timeMin=inicio.isoformat(),
            timeMax=fim.isoformat(),
            maxResults=50,
            singleEvents=True,
            orderBy="startTime"
        ).execute()

        conflitos = [
            evento for evento in resultado.get("items", [])
            if evento.get("status") != "cancelled"
            and evento.get("transparency") != "transparent"
        ]

        if conflitos:
            mensagens = [
                "Não criei a reunião porque encontrei conflito(s):"
            ]

            for evento in conflitos:
                mensagens.append(
                    f"- {format_event_time(evento)} | "
                    f"{evento.get('summary', 'Sem título')}"
                )

            return "\n".join(mensagens)

        # Monta os dados do evento
        evento = {
            "summary": titulo.strip(),
            "description": descricao.strip(),
            "start": {
                "dateTime": inicio.isoformat(),
                "timeZone": TIMEZONE
            },
            "end": {
                "dateTime": fim.isoformat(),
                "timeZone": TIMEZONE
            }
        }

        # Cria o compromisso
        criado = service.events().insert(
            calendarId="primary",
            body=evento
        ).execute()
        if not isinstance(criado, dict) or not criado.get("id"):
            return (
                "O Google Calendar não confirmou o ID do evento. "
                "Verifique a agenda antes de tentar novamente."
            )

        mensagem = (
                "⚽ FOOTBALL STAFF AI\n\n"
                "📅 Nova reunião agendada!\n\n"
                f"Assunto: {criado.get('summary')}\n"
                f"Data: {inicio.strftime('%d/%m/%Y')}\n"
                f"Horário: {inicio.strftime('%H:%M')} "
                f"às {fim.strftime('%H:%M')}\n"
                f"Link: {criado.get('htmlLink')}"
            )

        resultado_telegram = enviar_mensagem_telegram(mensagem)

        if resultado_telegram.startswith(TELEGRAM_SUCCESS_PREFIX):
            status_telegram = f"Notificação Telegram confirmada: {resultado_telegram}"
        else:
            status_telegram = (
                "A reunião foi criada, mas a notificação Telegram não foi "
                f"confirmada: {resultado_telegram}"
            )

        return (
            "Reunião criada com sucesso!\n"
            f"Título: {criado.get('summary')}\n"
            f"Início: {format_event_time(criado)}\n"
            f"Link: {criado.get('htmlLink')}\n"
            f"ID: {criado.get('id')}"
            f"\n{status_telegram}"
        )

    except (ValueError, FileNotFoundError) as error:
        return f"Erro: {error}"

    except HttpError as error:
        return f"Erro ao criar reunião no Google Calendar: {error}"


def editar_evento(
    event_id: str,
    novo_titulo: str = "",
    nova_data_inicio: str = "",
    nova_data_fim: str = "",
    nova_descricao: str = ""
) -> str:
    """
    Altera informações de uma reunião existente.

    Para alterar data ou horário, informe início e término.
    Os horários devem estar no formato AAAA-MM-DD HH:MM.
    """

    try:
        if not event_id.strip():
            return "Erro: ID do evento não informado."

        service = get_calendar_service()

        # Recupera os dados atuais do evento
        original = service.events().get(
            calendarId="primary",
            eventId=event_id
        ).execute()

        alteracoes = {}

        if novo_titulo.strip():
            alteracoes["summary"] = novo_titulo.strip()

        if nova_descricao:
            alteracoes["description"] = nova_descricao.strip()

        # Alteração de data e horário
        if bool(nova_data_inicio) != bool(nova_data_fim):
            return "Informe tanto a nova data de início quanto a de término."

        if nova_data_inicio and nova_data_fim:
            inicio = parse_datetime(nova_data_inicio)
            fim = parse_datetime(nova_data_fim)

            if fim <= inicio:
                return "Erro: o término deve ser posterior ao início."

            # Verifica conflitos, excluindo o próprio evento
            resultado = service.events().list(
                calendarId="primary",
                timeMin=inicio.isoformat(),
                timeMax=fim.isoformat(),
                maxResults=50,
                singleEvents=True,
                orderBy="startTime"
            ).execute()

            conflitos = [
                evento for evento in resultado.get("items", [])
                if evento.get("id") != event_id
                and evento.get("status") != "cancelled"
                and evento.get("transparency") != "transparent"
            ]

            if conflitos:
                return (
                    "Alteração não realizada. "
                    "Existem outros compromissos nesse horário."
                )

            alteracoes["start"] = {
                "dateTime": inicio.isoformat(),
                "timeZone": TIMEZONE
            }

            alteracoes["end"] = {
                "dateTime": fim.isoformat(),
                "timeZone": TIMEZONE
            }

        if not alteracoes:
            return "Nenhuma alteração foi informada."

        # Atualiza o evento
        atualizado = service.events().patch(
            calendarId="primary",
            eventId=event_id,
            body=alteracoes
        ).execute()

        horario = format_event_time(atualizado)

        mensagem = (
            "⚽ FOOTBALL STAFF AI\n\n"
            "📅 Reunião atualizada!\n\n"
            f"Assunto: {atualizado.get('summary')}\n"
            f"Data e horário: {horario}\n"
            f"Link: {atualizado.get('htmlLink')}"
        )

        resultado_telegram = enviar_mensagem_telegram(mensagem)

        return (
            "Reunião atualizada com sucesso!\n"
            f"Título: {atualizado.get('summary')}\n"
            f"Início: {horario}\n"
            f"Notificação Telegram: {resultado_telegram}"
        )

    except (ValueError, FileNotFoundError) as error:
        return f"Erro: {error}"

    except HttpError as error:
        return f"Erro ao editar reunião: {error}"


def cancelar_evento(event_id: str) -> str:
    """
    Cancela uma reunião existente no calendário principal.

    Utilize o ID do evento retornado pela ferramenta listar_eventos.
    """

    try:
        if not event_id.strip():
            return "Erro: ID do evento não informado."

        service = get_calendar_service()

        # Recupera os dados antes do cancelamento
        evento = service.events().get(
            calendarId="primary",
            eventId=event_id
        ).execute()

        titulo = evento.get("summary", "Sem título")
        horario = format_event_time(evento)

        # Cancela o compromisso
        service.events().delete(
            calendarId="primary",
            eventId=event_id
        ).execute()

        mensagem = (
            "⚽ FOOTBALL STAFF AI\n\n"
            "❌ Reunião cancelada!\n\n"
            f"Assunto: {titulo}\n"
            f"Data e horário: {horario}"
        )

        resultado_telegram = enviar_mensagem_telegram(mensagem)

        return (
            "Reunião cancelada com sucesso!\n"
            f"Título: {titulo}\n"
            f"Notificação Telegram: {resultado_telegram}"
        )

    except HttpError as error:
        return f"Erro ao cancelar reunião: {error}"

    except FileNotFoundError as error:
        return f"Erro: {error}"

