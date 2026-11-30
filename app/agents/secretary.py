from agno.agent import Agent
from agno.models.ollama import Ollama

from app.knowledge.knowledge_base import knowledge

# AGENTE SECRETÁRIO ================================================

agent = Agent(
    id="secretary_football",
    name="Secretário",
    role="Organiza agenda, compromissos e comunicação da comissão técnica.",
model=Ollama(
    id="qwen2.5:7b",
    host="http://localhost:11434",
    api_key=None
),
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
""",

    knowledge=knowledge,
    add_knowledge_to_context=True,
    search_knowledge=False,
    markdown=True
)


if __name__ == "__main__":
    agent.print_response(
        """A comissão técnica do Bahia precisa realizar uma reunião
para discutir a possível contratação de um volante.

Elabore uma pauta de reunião contendo:

1. Objetivo da reunião.
2. Assuntos que devem ser discutidos.
3. Informações que precisam ser apresentadas pelo Scout.
4. Informações que precisam ser apresentadas pelo Analista Tático.
5. Decisões que precisam ser tomadas.
6. Encaminhamentos e tarefas posteriores.

Organize a pauta de forma profissional e objetiva.
Não invente datas ou horários.
Responda em português brasileiro."""
    )