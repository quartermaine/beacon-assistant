"""Shared test data: the real Beacon docs and the real embedding model."""

import pytest
from fastembed import TextEmbedding

from beacon.chunking import Chunk, chunk_markdown, load_docs
from beacon.config import Settings


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings()


@pytest.fixture(scope="session")
def embedder(settings) -> TextEmbedding:
    return TextEmbedding(settings.embed_model)


@pytest.fixture(scope="session")
def chunks(settings) -> list[Chunk]:
    docs = load_docs(settings.docs_dir)
    return [c for doc_id, text in docs.items() for c in chunk_markdown(doc_id, text)]


@pytest.fixture(scope="session")
def vectors(embedder, chunks) -> list[list[float]]:
    """Computed once per test run, because embedding is the slow part."""
    return [v.tolist() for v in embedder.embed(c.text for c in chunks)]
