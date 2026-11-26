"""Tests for the hybrid retriever.

They use all the Beacon docs, the real embedding model and the real reranker, so they
check the quality of the results, not only that the code runs. The store is a
temporary local Chroma database, so Docker is not needed.
"""

import chromadb
import pytest
from fastembed.rerank.cross_encoder import TextCrossEncoder

from beacon.retriever import Retriever
from beacon.store import Store


@pytest.fixture(scope="module")
def retriever(tmp_path_factory, settings, embedder, chunks, vectors) -> Retriever:
    """Return a retriever over a store with all the Beacon docs.

    It is created once for the whole file, because loading the reranker is slow.
    """

    client = chromadb.PersistentClient(path=str(tmp_path_factory.mktemp("chroma")))

    store = Store(client, "beacon", settings.embed_model)

    store.upsert(chunks, vectors)

    return Retriever(store, embedder, TextCrossEncoder(settings.rerank_model))


def test_an_error_code_is_found_by_its_exact_name(retriever):
    """Keyword search must find an identifier by its exact spelling.

    Embedding models often miss codes like "BCN-2002", which is why BM25 is part of
    the search.
    """

    question = "What does error code BCN-2002 mean?"

    chunks = retriever.keyword_search(question=question, k=3)

    text = chunks[0].text

    assert "BCN-2002" in text


def test_a_question_in_other_words_is_found_by_meaning(retriever):
    """Vector search must find a section that uses different words.

    The question says "change my secret token", and the docs say "rotating keys",
    so keyword search alone would not find it.
    """

    question = "How can I change my secret token without an outage?"

    chunks = retriever.vector_search(question=question, k=3)

    ids = [c.id for c in chunks]

    assert "authentication#4" in ids


def test_the_full_search_fixes_a_vector_search_mistake(retriever):
    """The full search must put the right page first where vector search does not.

    Vector search ranks a chunk from another page first. Adding keyword search and
    the reranker moves the "authentication" page to the top.
    """

    question = "What happens to an API key that hasn't been used for a long time?"

    assert retriever.vector_search(question, k=1)[0].doc_id != "authentication"
    assert retriever.search(question, k=5)[0].chunk.doc_id == "authentication"


def test_search_returns_k_different_chunks_best_first(retriever):
    """Search must return k different chunks, sorted from best to worst.

    A chunk found by both searches must appear only once.
    """

    question = "How do I rotate an API key?"

    hits = retriever.search(question=question, k=5)
    scores = [hit.score for hit in hits]

    assert len(hits) == 5
    assert len({hit.chunk.id for hit in hits}) == 5
    assert scores == sorted(scores, reverse=True)


def test_an_empty_store_is_a_clear_error(tmp_path, settings, embedder):
    """Creating a retriever on an empty store must fail with a clear error.

    This happens when the service starts before the first ingestion.
    """

    client = chromadb.PersistentClient(path=str(tmp_path))
    store = Store(client, "beacon", settings.embed_model)

    with pytest.raises(ValueError):
        Retriever(store, embedder, reranker=None)


def test_keyword_search_ignores_chunks_without_any_matching_word(retriever):
    """Keyword search must not return chunks that share no word with the question.

    Otherwise BM25 returns the first chunks of the store with a score of 0, and the
    full search treats them as matches.
    """
    question = "xyzzy"

    chunks = retriever.keyword_search(question=question, k=3)

    assert chunks == []
