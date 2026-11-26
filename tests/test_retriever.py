"""Tests for the retriever, with all the real docs and the real models."""

import chromadb
import pytest
from fastembed.rerank.cross_encoder import TextCrossEncoder

from beacon.retriever import Retriever
from beacon.store import Store


@pytest.fixture(scope="module")
def retriever(tmp_path_factory, settings, embedder, chunks, vectors) -> Retriever:
    """Return a retriever over a store with all the Beacon docs."""
    client = chromadb.PersistentClient(path=str(tmp_path_factory.mktemp("chroma")))
    store = Store(client, "beacon", settings.embed_model)
    store.upsert(chunks, vectors)
    return Retriever(store, embedder, TextCrossEncoder(settings.rerank_model))


def test_an_error_code_is_found_by_its_exact_name(retriever):
    """Keyword search must find identifiers."""
    # TODO: keyword-search "What does error code BCN-2002 mean?" with k=3, and assert
    #       that "BCN-2002" is in the text of the first chunk
    pytest.fail("not written yet")


def test_a_question_in_other_words_is_found_by_meaning(retriever):
    """Vector search must find a page that uses different words."""
    # TODO: vector-search "How can I change my secret token without an outage?" with
    #       k=3, and assert that "authentication#4" (Rotating keys) is found
    pytest.fail("not written yet")


def test_the_full_search_fixes_a_vector_search_mistake(retriever):
    """Vector search alone puts the wrong page first for this question."""
    # TODO 1: question = "What happens to an API key that hasn't been used for a long time?"
    # TODO 2: assert that the first vector_search chunk is not from "authentication"
    # TODO 3: assert that the first search hit is from "authentication"
    pytest.fail("not written yet")


def test_search_returns_k_different_chunks_best_first(retriever):
    """Merging two searches must not create duplicates or lose the order."""
    # TODO 1: search any question with k=5
    # TODO 2: assert that there are 5 hits with 5 different chunk ids
    # TODO 3: assert that the scores go from high to low
    pytest.fail("not written yet")


def test_an_empty_store_is_a_clear_error(tmp_path, settings, embedder):
    """Starting before the first ingestion must explain the problem."""
    # TODO 1: make an empty store in tmp_path
    # TODO 2: expect a ValueError from Retriever(store, embedder, reranker=None)
    pytest.fail("not written yet")
