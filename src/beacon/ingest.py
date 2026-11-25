"""Ingestion job: make the vector store match the docs folder.

Chunks the Markdown docs, embeds the chunks and writes them to the store. Running it
again is safe: existing chunks are replaced, and outdated ones are deleted.

Run it after the docs change:
    uv run python -m beacon.ingest
"""

from pathlib import Path

from fastembed import TextEmbedding

from beacon.chunking import Chunk, chunk_markdown, load_docs
from beacon.config import Settings
from beacon.store import Store, connect


def load_chunks(docs_dir: Path) -> list[Chunk]:
    """Return the chunks of all Markdown docs in the folder."""
    docs = load_docs(docs_dir)

    return [c for doc_id, text in docs.items() for c in chunk_markdown(doc_id, text)]


def ingest(store: Store, embedder: TextEmbedding, docs_dir: Path) -> int:
    """Make the store match the docs, and return the number of stored chunks.

    The store is changed only after all chunks are embedded, so a failure before that
    leaves it as it was. New chunks are written before outdated ones are deleted.

    Raises:
        ValueError: if the folder has no chunks.
    """
    chunks = load_chunks(docs_dir)

    if not chunks:
        raise ValueError(f"No chunks found in {docs_dir}")

    vectors = [v.tolist() for v in embedder.embed(c.text for c in chunks)]
    store.upsert(chunks=chunks, vectors=vectors)
    store_ids = store.ids()
    new_ids = {c.id for c in chunks}
    outdated_ids = store_ids - new_ids

    store.delete(outdated_ids)

    return store.count()


def main() -> None:
    """Ingest the docs from the settings into the Chroma server."""
    settings = Settings()
    store = connect(settings)
    embedder = TextEmbedding(settings.embed_model)

    count = ingest(store=store, embedder=embedder, docs_dir=settings.docs_dir)

    print(f"Chunks after ingestion : {count}")


if __name__ == "__main__":
    main()
