"""Ingestão explícita; atualizar um índice existente exige --atualizar."""

import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(description="Indexar os documentos do Football Staff AI")
    parser.add_argument(
        "--atualizar",
        action="store_true",
        help="atualizar o conteúdo dos documentos já indexados, sem recriar a coleção",
    )
    args = parser.parse_args(argv)

    # Exibir ajuda não precisa carregar os embeddings nem abrir a base vetorial.
    from app.knowledge.knowledge_base import ingest_documents

    ingest_documents(atualizar=args.atualizar)


if __name__ == "__main__":
    main()

