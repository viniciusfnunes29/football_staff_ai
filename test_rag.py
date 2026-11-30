from app.knowledge.knowledge_base import knowledge

results = knowledge.search(
    """
    Critérios de scouting para seleção e contratação de jogadores:
    atributos obrigatórios e desejáveis, avaliação técnica,
    tática, física e psicossocial, identificação de talentos,
    tratamento de dados ausentes e comparação justa entre candidatos.
    """,
    max_results=8
)

for i, document in enumerate(results, start=1):
    print(f"\n========== DOCUMENTO {i} ==========")
    print(document.content[:2000])