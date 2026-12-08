import argparse
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

USER_ID = "staff_bahia"
SESSION_ATENDIMENTO = "football-staff-atendimento"
SESSION_DEMO = "football-staff-demonstracao-v2"
SESSION_PERGUNTAS = "football-staff-perguntas-rag"
LEAGUE_ID = 71
SEASON = 2024


# Imports locais mantêm o menu e a consulta SQLite independentes do carregamento
# do modelo, da base vetorial e do Team usado no atendimento livre.
def executar_fluxo_demonstracao(*args, **kwargs):
    from app.agents.demo import executar_fluxo_demonstracao as executar

    return executar(*args, **kwargs)


def responder_pergunta_tatica(*args, **kwargs):
    from app.agents.demo import responder_pergunta_tatica as responder

    return responder(*args, **kwargs)


def agendar_reuniao_da_demonstracao(*args, **kwargs):
    from app.agents.demo import agendar_reuniao_da_demonstracao as agendar

    return agendar(*args, **kwargs)


def consultar_jogador(*args, **kwargs):
    from app.database.player_database import consultar_jogador as consultar

    return consultar(*args, **kwargs)


def executar_atendimento(*args, **kwargs):
    from app.agents.atendimento import executar_atendimento as executar

    return executar(*args, **kwargs)


def iniciar_atendimento():
    print("\nFootball Staff AI — atendimento livre")
    print("O Manager coordena os especialistas; este modo pode demorar mais.")
    print("Digite 'sair' para encerrar ou '/nova' para iniciar outra conversa.")

    try:
        from app.agents.team import team
    except Exception as error:
        print(f"Não foi possível iniciar a comissão técnica: {error}")
        return

    session_id = f"{SESSION_ATENDIMENTO}-{uuid4().hex}"
    while True:
        mensagem = input("\nVocê: ").strip()
        if mensagem.lower() in ("sair", "/sair", "0"):
            return
        if mensagem.lower() == "/nova":
            session_id = f"{SESSION_ATENDIMENTO}-{uuid4().hex}"
            print("Nova conversa iniciada. Os registros anteriores foram preservados.")
            continue
        if not mensagem:
            continue

        try:
            resultado = executar_atendimento(
                team,
                mensagem,
                user_id=USER_ID,
                session_id=session_id,
            )
            if resultado.reiniciar_sessao:
                session_id = f"{SESSION_ATENDIMENTO}-{uuid4().hex}"
                print(
                    "Nova conversa preparada para a próxima mensagem, sem reutilizar "
                    "o plano que falhou. Nenhuma tarefa foi repetida automaticamente."
                )
        except Exception as error:
            print(f"\nNão foi possível concluir o atendimento: {error}")


def executar_demonstracao():
    print(f"\nRecomendação guiada — Brasileirão {SEASON} (liga {LEAGUE_ID})")
    print("Scout: consulta jogadores. Analista: avalia com os documentos do RAG.")
    posicao = input(
        "Posição (ex.: volante, atacante, zagueiro, lateral, goleiro; Enter cancela): "
    ).strip()
    if not posicao:
        print("Recomendação cancelada.")
        return None

    minutos_informados = input("Mínimo de minutos na temporada [900]: ").strip()
    try:
        minutos_minimos = int(minutos_informados) if minutos_informados else 900
        if minutos_minimos < 0:
            raise ValueError
    except ValueError:
        print("Informe um número inteiro de minutos, igual ou maior que zero.")
        return None

    print(f"\nFiltro: {posicao} | pelo menos {minutos_minimos} minutos.")
    try:
        resultado = executar_fluxo_demonstracao(
            USER_ID,
            SESSION_DEMO,
            posicao_alvo=posicao,
            league_id=LEAGUE_ID,
            season=SEASON,
            minutos_minimos=minutos_minimos,
        )
    except Exception as error:
        print(f"\nNão foi possível concluir a recomendação: {error}")
        return None

    print(f"\n{resultado.relatorio}")
    print("\nPara agendar uma reunião sobre essa recomendação, use a opção 4.")
    return resultado


def perguntar_criterios():
    print("\nPergunta sobre critérios e tática — resposta baseada nos documentos")
    print("Exemplo: Quais critérios avaliar em um volante?")
    pergunta = input("Sua pergunta (Enter cancela): ").strip()
    if not pergunta:
        return
    try:
        resposta = responder_pergunta_tatica(USER_ID, SESSION_PERGUNTAS, pergunta)
        print(f"\n{resposta}")
    except Exception as error:
        print(f"\nNão foi possível responder com os documentos: {error}")


def consultar_jogador_no_menu():
    print(f"\nConsulta ao banco — Brasileirão {SEASON} (liga {LEAGUE_ID})")
    print("Exemplos: Éverton Ribeiro; Lucas Moura. Esta consulta não usa o modelo.")
    nome = input("Nome do jogador (Enter cancela): ").strip()
    if not nome:
        return
    try:
        print(f"\n{consultar_jogador(nome, temporada=SEASON, liga_id=LEAGUE_ID)}")
    except Exception as error:
        print(f"\nNão foi possível consultar o jogador: {error}")


def agendar_ultima_recomendacao(resultado):
    if resultado is None:
        print("\nFaça uma recomendação na opção 1 antes de agendar a reunião.")
        return

    print("\nAgenda da comissão — ferramentas de Calendar e Telegram do Secretário")
    print(f"Jogador avaliado: {resultado.candidato_selecionado}")
    data_inicio = input(
        "Data e hora na Bahia (AAAA-MM-DD HH:MM; Enter cancela): "
    ).strip()
    if not data_inicio:
        print("Agendamento cancelado.")
        return

    duracao_informada = input("Duração em minutos [60]: ").strip()
    try:
        duracao = int(duracao_informada) if duracao_informada else 60
        if not 1 <= duracao <= 480:
            raise ValueError
    except ValueError:
        print("Informe uma duração inteira entre 1 e 480 minutos.")
        return

    titulo = (
        f"Reunião técnica: avaliar {resultado.candidato_selecionado} "
        f"para {resultado.posicao_alvo}"
    )
    print(f"\nEvento: {titulo}")
    print(f"Início: {data_inicio} | Duração: {duracao} minutos | Fuso: Bahia")
    confirmacao = input(
        "Confirma criar no Google Calendar e notificar pelo Telegram? (s/N): "
    ).strip().lower()
    if confirmacao not in ("s", "sim"):
        print("Agendamento cancelado; nenhum evento foi criado.")
        return

    try:
        print("\nVerificando conflitos e solicitando a criação do evento...")
        retorno = agendar_reuniao_da_demonstracao(
            resultado, data_inicio, duracao_minutos=duracao
        )
        print(f"\n{retorno}")
    except Exception as error:
        print(
            "Falha durante o agendamento. Confira o calendário antes de "
            f"tentar novamente: {error}"
        )


def mostrar_exemplos():
    print(
        "\nExemplos para testar\n"
        "1 — Recomendação: digite volante e aceite o mínimo de 900 minutos.\n"
        "    Repita com atacante ou goleiro para comparar as recomendações.\n"
        "2 — RAG: Quais critérios avaliar em um volante?\n"
        "    RAG: Como comparar atacantes com tempos de jogo diferentes?\n"
        "3 — Banco: Éverton Ribeiro ou Lucas Moura.\n"
        "4 — Depois da recomendação, informe uma data futura e confirme o envio.\n"
        "    Enter ou 'n' na confirmação cancela o agendamento.\n"
        f"Os dados esportivos desta demonstração são da temporada {SEASON}."
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Football Staff AI — demonstração guiada")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument(
        "--livre", action="store_true", help="abrir o atendimento livre com o Manager"
    )
    modo.add_argument(
        "--diagnostico", action="store_true", help="verificar chamadas de ferramentas do Ollama"
    )
    args = parser.parse_args(argv)
    if args.diagnostico:
        from app.diagnostico import main as diagnosticar

        return diagnosticar()
    if args.livre:
        iniciar_atendimento()
        return

    ultima_recomendacao = None
    while True:
        print("\n" + "=" * 50)
        print("             FOOTBALL STAFF AI")
        print("              DEMONSTRAÇÃO GUIADA")
        print(f"       Brasileirão {SEASON} — competição {LEAGUE_ID}")
        print("=" * 50)
        print("1 - Recomendar jogador com Scout e Analista")
        print("2 - Perguntar sobre critérios e tática (RAG)")
        print("3 - Consultar jogador no banco")
        print("4 - Agendar reunião sobre a última recomendação")
        print("5 - Ver exemplos para testar")
        print("0 - Encerrar")
        opcao = input("\nSelecione uma opção: ").strip()

        if opcao == "1":
            # Uma tentativa nova invalida a seleção anterior, inclusive se
            # ela for cancelada ou falhar antes de produzir outro resultado.
            ultima_recomendacao = None
            ultima_recomendacao = executar_demonstracao()
        elif opcao == "2":
            perguntar_criterios()
        elif opcao == "3":
            consultar_jogador_no_menu()
        elif opcao == "4":
            agendar_ultima_recomendacao(ultima_recomendacao)
        elif opcao == "5":
            mostrar_exemplos()
        elif opcao == "0":
            print("\nFootball Staff AI encerrado.")
            return
        else:
            print("\nOpção inválida. Escolha um número de 0 a 5.")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print("\n\nFootball Staff AI encerrado.")

