from agno.models.ollama import Ollama
from agno.team import Team
from agno.team.mode import TeamMode

from app.agents.scout import agent as scout
from app.agents.analyst import agent as analyst
from app.agents.secretary import agent as secretary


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
    Precisamos avaliar a possível contratação de um volante.

    Delegue ao Scout:
    Apresente três critérios metodológicos para avaliar
    um volante.

    Delegue ao Analista Tático:
    Apresente três características táticas relevantes
    para essa posição.

    Não envolva o Secretário nesta tarefa.

    Não invente jogadores, estatísticas ou informações.
    Responda em português brasileiro.
    """,
    stream=False,
    show_member_responses=True
)