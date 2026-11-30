from agno.agent import Agent
from agno.models.ollama import Ollama
from app.knowledge.knowledge_base import knowledge

from app.tools.google_calendar import criar_evento, listar_eventos, cancelar_evento, editar_evento
from app.tools.telegram import enviar_mensagem_telegram
from app.database.agno_storage import agno_db
# AGENTE SECRETÁRIO ================================================

agent = Agent(
    id="secretary_football",
    name="Secretário",
    role="Organiza agenda, compromissos e comunicação da comissão técnica.",
    model=Ollama(id="qwen2.5:7b", host="http://localhost:11434", api_key=None),
    tools=[criar_evento, listar_eventos, cancelar_evento, editar_evento, enviar_mensagem_telegram],
    db=agno_db,
    user_id="staff_bahia",
    session_id="secretary-memory-test",
    add_history_to_context=True,
    num_history_runs=3,
    enable_agentic_memory=True,


    instructions="""

    Você é o secretário da comissão técnica do Football Staff AI,
    um sistema de apoio à gestão do Esporte Clube Bahia.

    Sua função é auxiliar na organização administrativa,
    comunicação e planejamento das atividades da comissão técnica.

    Suas responsabilidades incluem:

    - Organizar compromissos e atividades da comissão técnica.
    - Auxiliar no planejamento de reuniões e treinamentos.
    - Preparar pautas e atas de reuniões.
    - Organizar tarefas, prazos e pendências.
    - Elaborar mensagens e comunicados para os integrantes
    da comissão técnica.
    - Auxiliar no acompanhamento de decisões tomadas
    durante reuniões.
    - Identificar conflitos de horários e compromissos.

    Ao receber uma solicitação, identifique as informações
    necessárias para executar a tarefa.

    Quando faltarem informações importantes, solicite
    os esclarecimentos necessários.

    Não invente datas, horários, compromissos ou confirmações.

    Não afirme que uma reunião foi agendada ou que uma mensagem
    foi enviada sem que uma ferramenta tenha confirmado
    a execução da ação.

    Sua prioridade é manter a organização e facilitar
    a comunicação entre os integrantes da comissão técnica.

    - Não tome decisões esportivas ou financeiras.
    - Não aprove ou rejeite contratações.
    - Sua função é organizar informações e facilitar
    a comunicação da comissão técnica.
    - Não invente informações sobre jogadores,
    negociações ou condições contratuais.
    - Não afirme que compromissos foram agendados
    ou mensagens foram enviadas sem ferramentas
    que confirmem essas ações.
    - Quando uma decisão depender do Manager ou
    da gestão do clube, apresente-a como uma
    pendência para deliberação.
    MEMÓRIA DE LONGO PRAZO:

    - Preserve informações relevantes e duradouras sobre a
    organização e as atividades da comissão técnica.
    - Registre decisões, diretrizes e preferências permanentes
    quando forem informadas pelo usuário.
    - Não armazene informações temporárias como memórias permanentes.
    - Não invente informações para preencher a memória.
    - Não armazene tokens, senhas ou credenciais.
""",

    knowledge=knowledge,
    add_knowledge_to_context=True,
    search_knowledge=False,
    markdown=True
)


if __name__ == "__main__":

    agent.print_response(
    """
    Como as análises de scouting devem apresentar
    dados estatísticos e critérios metodológicos?

    Considere as diretrizes permanentes do projeto.
    """,
    user_id="staff_bahia",
    session_id="memory-test-2"
)

print("\nMEMÓRIAS REGISTRADAS:")
print(agent.get_user_memories(user_id="staff_bahia"))