
from dotenv import load_dotenv

# Carrega as variáveis antes de importar os agentes
load_dotenv()

from app.agents.team import team


# CONFIGURAÇÕES ================================================

USER_ID = "staff_bahia"

SESSION_ATENDIMENTO = "football-staff-atendimento"
SESSION_DEMO = "football-staff-demonstracao"


# ATENDIMENTO ================================================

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


# DEMONSTRAÇÃO ================================================

def executar_demonstracao():

    print("\nIniciando demonstração integrada...")
    print("Essa operação pode levar alguns minutos.\n")

    prompt = """
    A comissão técnica do Bahia precisa avaliar três opções
    para a posição de volante no Brasileirão 2024.

    COMPETIÇÃO:
    - Liga ID: 71
    - Temporada: 2024

    ETAPA 1 - SCOUT

    Consulte o banco SQLite e encontre três jogadores
    que atuaram como meio-campistas.

    Apresente:
    - Nome
    - Equipe
    - Idade
    - Minutos jogados
    - Nota média
    - Passes-chave
    - Desarmes
    - Interceptações

    ETAPA 2 - ANALISTA TÁTICO

    Avalie os jogadores encontrados pelo Scout.

    Consulte os dados disponíveis no SQLite e utilize
    os critérios metodológicos do RAG.

    Separe dados objetivos, interpretações e limitações.

    ETAPA 3 - MANAGER

    Consolide as análises e apresente uma recomendação
    preliminar para a comissão técnica.

    Não tome decisões definitivas de contratação.

    ETAPA 4 - SECRETÁRIO

    Após concluir a análise, solicite ao Secretário
    o envio de uma mensagem pelo Telegram comunicando
    que a avaliação preliminar foi concluída.

    Não crie compromissos no Google Calendar.

    REGRAS:
    - Não invente jogadores ou estatísticas.
    - Utilize os dados reais do banco.
    - Informe quando não encontrar informações suficientes.
    - Responda em português brasileiro.
    """

    try:
        team.print_response(
            prompt,
            user_id=USER_ID,
            session_id=SESSION_DEMO,
            add_history_to_context=True,
            stream=True,
            show_member_responses=True,
            debug_mode=False
        )

    except Exception as error:
        print(f"\nErro na demonstração: {error}")


# MENU PRINCIPAL ==============================================

def main():

    while True:

        print("\n" + "=" * 50)
        print("             FOOTBALL STAFF AI")
        print("       SISTEMA MULTIAGENTE DE FUTEBOL")
        print("=" * 50)

        print("\n1 - Iniciar atendimento com a comissão técnica")
        print("2 - Executar demonstração integrada")
        print("0 - Encerrar aplicação")

        opcao = input("\nSelecione uma opção: ").strip()

        if opcao == "1":
            iniciar_atendimento()

        elif opcao == "2":
            executar_demonstracao()

        elif opcao == "0":
            print("\nFootball Staff AI encerrado.")
            break

        else:
            print("\nOpção inválida. Tente novamente.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nFootball Staff AI encerrado.")
