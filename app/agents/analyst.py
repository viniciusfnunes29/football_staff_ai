from agno.agent import Agent
from agno.models.ollama import Ollama
from app.knowledge.knowledge_base import knowledge
from app.database.player_database import buscar_jogadores, consultar_jogador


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
tools=[buscar_jogadores, consultar_jogador],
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

- Utilize as ferramentas de consulta ao SQLite para obter
  dados reais dos jogadores.
- Não invente estatísticas ou informações cadastrais.
- Utilize o RAG para fundamentar critérios metodológicos.
- Diferencie dados encontrados de interpretações próprias.
- Informe quando não encontrar dados suficientes.
- Considere a temporada e a competição dos registros.
""",
    
    knowledge=knowledge,
    add_knowledge_to_context=True,
    search_knowledge=False,
    markdown=True

)

if __name__ == "__main__":
    agent.print_response(
       """Analise os dados estatísticos de um dos jogadores encontrados
no banco de dados.

Utilize os critérios metodológicos disponíveis no RAG.
Separe dados objetivos, interpretação tática e limitações."""
    )   