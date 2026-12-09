from pathlib import Path
import sys

from agno.knowledge.knowledge import Knowledge
from agno.knowledge.embedder.sentence_transformer import SentenceTransformerEmbedder
from agno.vectordb.chroma import ChromaDb


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DOCUMENTS_DIR = PROJECT_ROOT / "data" / "documents"
VECTOR_DB_DIR = PROJECT_ROOT / "data" / "vector_db"


knowledge = Knowledge(
    max_results=3,
    vector_db=ChromaDb(
        collection="football_staff_knowledge",
        path=str(VECTOR_DB_DIR),
        persistent_client=True,
        embedder=SentenceTransformerEmbedder(
            id="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        ),
    )
)


def ingest_documents(atualizar: bool = False):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")

    if not DOCUMENTS_DIR.exists():
        raise FileNotFoundError(
            f"Pasta de documentos não encontrada: {DOCUMENTS_DIR}"
        )

    if atualizar:
        print("Atualizando documentos no índice existente...")
    else:
        print("Iniciando ingestão; documentos já indexados serão preservados...")

    knowledge.insert(
        path=str(DOCUMENTS_DIR),
        upsert=True,
        skip_if_exists=not atualizar,
    )

    print("Ingestão finalizada.")
    print("Testando recuperação de conhecimento...")

    results = knowledge.search(
        "Quais são os critérios de scouting e contratação de jogadores?",
        max_results=3
    )

    if not results:
        raise RuntimeError(
            "Nenhum resultado encontrado. Verifique a ingestão dos documentos."
        )

    print(f"Teste concluído: {len(results)} resultado(s) recuperado(s).")

    for i, result in enumerate(results, start=1):
        print(f"\n--- Resultado {i} ---")
        print(result.content[:500])


if __name__ == "__main__":
    ingest_documents()
