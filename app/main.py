from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.agents.demo import (
    agendar_reuniao_da_demonstracao,
    executar_fluxo_demonstracao,
)
from app.agents.team import team


USER_ID = "staff_bahia"
SESSION_ATENDIMENTO = "football-staff-atendimento"
SESSION_DEMO = "football-staff-demonstracao-v2"


def iniciar_atendimento():
    print("\nFootball Staff AI - Atendimento")
    print("Digite 'sair' para voltar ao menu.")

    while True:
        mensagem = input("\nVocê: ").strip()

        if mensagem.lower() in ["sair", "/sair", "0"]:
            break

        if not mensagem:
            continue

        try:
            team.print_response(
                mensagem,
                user_id=USER_ID,
                session_id=SESSION_ATENDIMENTO,
                add_history_to_context=True,
                stream=True,
                show_member_responses=False,
                debug_mode=False
            )
        except Exception as error:
            print(f"\nErro durante o atendimento: {error}")


def executar_demonstracao():
    print("\nIniciando fluxo Scout → Analista → Secretário...\n")
    posicao = input(
        "Qual posição deseja avaliar? (ex.: atacante, volante): "
    ).strip()
    if not posicao:
        print("Posição não informada; fluxo cancelado.")
        return

    try:
        resultado = executar_fluxo_demonstracao(
            USER_ID,
            SESSION_DEMO,
            posicao_alvo=posicao,
        )
    except Exception as error:
        print(f"\nErro na avaliação; nenhum evento foi criado: {error}")
        return

    print(f"\n{resultado.relatorio}")

    data_inicio = input(
        "\nData e hora da reunião (AAAA-MM-DD HH:MM; Enter cancela): "
    ).strip()
    if not data_inicio:
        print("Agendamento cancelado; nenhum evento foi criado.")
        return

    duracao_informada = input("Duração em minutos [60]: ").strip()
    try:
        duracao = int(duracao_informada) if duracao_informada else 60
        titulo = (
            f"Reunião técnica: avaliar {resultado.candidato_selecionado} "
            f"para {resultado.posicao_alvo}"
        )
        print(
            f"\nO Secretário criará no calendário: {titulo}\n"
            f"Início: {data_inicio} | Duração: {duracao} minutos"
        )
        confirmacao_usuario = input(
            "Confirma criar o evento e notificar pelo Telegram? (s/N): "
        ).strip().lower()
        if confirmacao_usuario not in ("s", "sim"):
            print("Agendamento cancelado; nenhum evento foi criado.")
            return

        print("\nSecretário: verificando conflitos e criando a reunião...")
        confirmacao = agendar_reuniao_da_demonstracao(
            resultado,
            data_inicio,
            duracao_minutos=duracao,
        )
    except Exception as error:
        print(
            "Falha durante o agendamento. Confira o calendário antes de "
            f"tentar novamente: {error}"
        )
        return

    print(confirmacao)


def main():
    while True:
        print("\n" + "=" * 50)
        print("             FOOTBALL STAFF AI")
        print("       SISTEMA MULTIAGENTE DE FUTEBOL")
        print("=" * 50)
        print("\n1 - Iniciar atendimento com a comissão técnica")
        print("2 - Fluxo integrado: Scout, Analista e Secretário")
        print("3 - Encerrar aplicação")

        opcao = input("\nSelecione uma opção: ").strip()

        if opcao == "1":
            iniciar_atendimento()
        elif opcao == "2":
            executar_demonstracao()
        elif opcao in ("3", "0"):
            print("\nFootball Staff AI encerrado.")
            break
        else:
            print("\nOpção inválida. Tente novamente.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nFootball Staff AI encerrado.")
