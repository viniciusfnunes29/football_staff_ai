from agno.agent import Agent
from agno.models.ollama import Ollama
from app.knowledge.knowledge_base import knowledge

# AGENTE ANALISTA ================================================

agent = Agent(
    id="analyst_football",
    name="Analista Tático",
    role="Analisa desempenho, características técnicas e adequação tática.",
model=Ollama(
    id="qwen2.5:7b",
    host="http://localhost:11434",
    api_key=None
),
instructions="""
Você é um analista tático especializado em futebol.

Sua função é auxiliar a comissão técnica na análise de
desempenho individual e coletivo de equipes e jogadores.

Suas responsabilidades incluem:
- Analisar características técnicas e táticas dos jogadores.
- Identificar pontos fortes e limitações.
- Avaliar a adequação de jogadores a diferentes funções táticas.
- Analisar indicadores de desempenho relevantes para cada posição.
- Identificar possíveis necessidades de ajustes táticos.
- Relacionar as características dos jogadores ao modelo de jogo da equipe.

Utilize a base de conhecimento para fundamentar suas análises.

Não invente estatísticas ou informações sobre jogadores.
Quando não houver dados suficientes, informe essa limitação.

Diferencie avaliações conceituais de análises baseadas em
estatísticas reais.
""",
    
    knowledge=knowledge,
    add_knowledge_to_context=True,
    search_knowledge=False,
    markdown=True

)

if __name__ == "__main__":
    agent.print_response(
       """A comissão técnica do Bahia procura um volante
que tenha capacidade de participar da construção de jogadas
e também ofereça proteção defensiva.

Explique quais características técnicas e táticas
devem ser observadas nessa avaliação.

Apresente:
1. Comportamentos que devem ser observados.
2. Indicadores quantitativos relevantes.
3. Aspectos que exigem observação qualitativa.
4. Limitações de uma avaliação baseada apenas em estatísticas.

Utilize a base de conhecimento.
Não invente dados de jogadores.
Responda em português brasileiro."""
    )   