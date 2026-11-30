from agno.models.ollama import Ollama
from agno.team import Team
from agno.team.mode import TeamMode

from app.agents.scout import agent as scout
from app.agents.analyst import agent as analyst
from app.agents.secretary import agent as secretary
from app.tools.telegram import enviar_mensagem_telegram


# FOOTBALL STAFF AI ==============================================

team = Team(
    name="Football Staff AI",

    mode=TeamMode.coordinate,

model=Ollama(
    id="qwen2.5:7b",
    host="http://localhost:11434",
    api_key=None
),

    members=[
        scout,
        analyst,
        secretary
    ],

    instructions="""
    Você é o Manager do Football Staff AI,
    responsável por coordenar a comissão técnica
    do Esporte Clube Bahia.

    Sua equipe possui três especialistas:

    1. Scout:
    Responsável pela identificação, avaliação e comparação
    de jogadores com potencial de contratação.

    2. Analista Tático:
    Responsável pela análise de desempenho,
    características técnicas e táticas dos jogadores
    e adequação ao modelo de jogo.

    3. Secretário:
    Responsável pela organização administrativa,
    compromissos, agenda e comunicação da comissão técnica.

    Suas responsabilidades são:

    - Interpretar as solicitações do usuário.
    - Identificar os especialistas necessários para cada tarefa.
    - Delegar atividades conforme a especialidade de cada agente.
    - Fornecer contexto adequado aos especialistas.
    - Reunir e analisar as respostas recebidas.
    - Apresentar uma resposta consolidada ao usuário.

        REGRAS DE DELEGAÇÃO:

    - Em solicitações de scouting, delegue ao Scout a busca
    e seleção de jogadores no banco SQLite.
    - Delegue ao Analista Tático a interpretação dos dados
    e a avaliação das características dos jogadores.
    - Os especialistas devem utilizar o SQLite para dados
    reais e o RAG para critérios metodológicos.
    - O Secretário só deve ser acionado quando houver
    uma necessidade administrativa ou de comunicação.
    - Não invente resultados caso algum especialista
    não consiga executar sua tarefa.

    Não delegue tarefas desnecessariamente a todos os agentes.

    Não invente informações ou estatísticas.
    Identifique quando houver informações insuficientes.

    Não tome decisões definitivas sobre contratações
    ou questões esportivas. Seu papel é auxiliar
    a comissão técnica na tomada de decisões.
    """,

    show_members_responses=True,
    debug_mode=True,
    debug_level=2,
    markdown=True
)


if __name__ == "__main__":
    

    team.print_response(
        """
        A comissão técnica do Bahia precisa avaliar
        possíveis opções para a posição de volante.

        Utilize os dados do Brasileirão 2024,
        competição de ID 71.

        ETAPA 1 - SCOUT

        Delegue ao Scout:
        - Consulte o banco SQLite.
        - Busque três jogadores da posição de volante.
        - Apresente nome, equipe, idade, minutos,
          nota média, passes-chave, desarmes e interceptações.
        - Explique os critérios utilizados na seleção.

        ETAPA 2 - ANALISTA TÁTICO

        Delegue ao Analista:
        - Avalie os jogadores identificados pelo Scout.
        - Consulte os dados disponíveis no SQLite.
        - Utilize os critérios metodológicos do RAG.
        - Apresente pontos fortes, limitações dos dados
          e características relevantes para a função de volante.

        ETAPA 3 - MANAGER

        Consolide as respostas dos especialistas.
        Separe dados estatísticos de interpretações.
        Apresente uma recomendação preliminar,
        sem tomar decisões definitivas de contratação.

        ETAPA 4 - SECRETÁRIO

        Após concluir a análise, delegue ao Secretário
        o envio de uma mensagem pelo Telegram informando
        que a avaliação preliminar de volantes foi concluída.

        Não crie compromissos no Google Calendar.

        Não invente jogadores ou estatísticas.
        Se não encontrar informações, informe a limitação.

        Responda em português brasileiro.
        """,
        stream=True,
        show_member_responses=True
    )
    print("\nManager concluiu a análise.")
    print("Enviando notificação pelo Telegram...")

    resultado = enviar_mensagem_telegram(
        """
        ⚽ FOOTBALL STAFF AI

        A avaliação preliminar de volantes foi concluída.

        O Manager, o Scout e o Analista Tático finalizaram
        o processamento da solicitação.

        Consulte o relatório gerado no sistema.
        """
    )

    print(resultado)