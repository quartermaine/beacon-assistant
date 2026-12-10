"""Shared test data: the real Beacon docs and the real embedding model."""

import chromadb
import pytest
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

from beacon.chunking import Chunk, chunk_markdown, load_docs
from beacon.config import Settings
from beacon.retriever import Retriever
from beacon.store import Store


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Return the real settings, read once per test run."""
    return Settings()


@pytest.fixture(scope="session")
def needs_keys(settings):
    """Skip the test if the keys for the primary and fallback models are missing."""
    if not settings.gemini_api_key or not settings.openrouter_api_key:
        pytest.skip("GEMINI_API_KEY and OPENROUTER_API_KEY are not set")


@pytest.fixture(scope="session")
def embedder(settings) -> TextEmbedding:
    """Return the real embedding model, loaded once per test run."""
    return TextEmbedding(settings.embed_model)


@pytest.fixture(scope="session")
def chunks(settings) -> list[Chunk]:
    """Return every chunk of the real Beacon docs (79 today)."""
    docs = load_docs(settings.docs_dir)
    return [c for doc_id, text in docs.items() for c in chunk_markdown(doc_id, text)]


@pytest.fixture(scope="session")
def vectors(embedder, chunks) -> list[list[float]]:
    """Computed once per test run, because embedding is the slow part."""
    return [v.tolist() for v in embedder.embed(c.text for c in chunks)]


@pytest.fixture(scope="session")
def retriever(tmp_path_factory, settings, embedder, chunks, vectors) -> Retriever:
    """Return a retriever over a store with all the Beacon docs.

    It is created once per test run, because loading the reranker is slow.
    """

    client = chromadb.PersistentClient(path=str(tmp_path_factory.mktemp("chroma")))

    store = Store(client, "beacon", settings.embed_model)

    store.upsert(chunks, vectors)

    return Retriever(store, embedder, TextCrossEncoder(settings.rerank_model))
