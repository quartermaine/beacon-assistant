"""Tests for the store, with the real docs in a temporary Chroma database."""

import chromadb
import pytest

from beacon.store import SearchHit, Store


def open_store(path, embed_model) -> Store:
    """Open the Chroma database in a folder, as the app does after a restart."""
    return Store(chromadb.PersistentClient(path=str(path)), "beacon", embed_model)


@pytest.fixture
def store(tmp_path, settings, chunks, vectors) -> Store:
    """A store that contains all the Beacon docs."""
    store = open_store(tmp_path, settings.embed_model)
    store.upsert(chunks, vectors)
    return store


def search(store, embedder, question, k=3) -> list[SearchHit]:
    """Embed a question and return the k closest chunks, best first."""
    vector = next(iter(embedder.query_embed(question))).tolist()
    return store.query(vector, k)


@pytest.mark.usefixtures("store")  # fills tmp_path with the docs
def test_all_docs_survive_a_restart(tmp_path, settings, chunks):
    """Reopening the database gives back every chunk, unchanged.

    The store must keep its data on disk, not only in memory.
    """
    reopened = open_store(tmp_path, settings.embed_model)

    assert sorted(reopened.all_chunks(), key=lambda c: c.id) == sorted(
        chunks, key=lambda c: c.id
    )


def test_ingesting_the_same_docs_again_adds_nothing(store, chunks, vectors):
    """Upserting the same chunks twice keeps one copy of each.

    Ingestion runs again after every docs change, so it must not make duplicates.
    """
    store.upsert(chunks, vectors)

    assert store.count() == len(chunks)


@pytest.mark.usefixtures("store")  # fills tmp_path with the docs
def test_a_store_built_with_another_model_is_rejected(tmp_path):
    """Opening a store with a different embedding model fails at once.

    Vectors from two models cannot be compared, so mixing them would give wrong
    search results without any error.
    """
    with pytest.raises(ValueError, match="other-model"):
        open_store(tmp_path, "other-model")


@pytest.mark.parametrize(
    ("question", "expected_id"),
    [
        ("How do I rotate an API key?", "authentication#4"),
        ("How many events can one batch request contain?", "ingestion-api#2"),
        ("How long do you keep raw events?", "data-retention#0"),
    ],
)
def test_a_customer_question_finds_the_right_section(
    store, embedder, question, expected_id
):
    """A real customer question finds the section that answers it, best first."""
    hits = search(store, embedder, question)
    ids = [h.chunk.id for h in hits]
    scores = [h.score for h in hits]

    assert expected_id in ids
    assert scores == sorted(scores, reverse=True)


def test_an_edited_section_replaces_the_old_text(store, embedder, chunks):
    """Upserting an edited chunk replaces the old version under the same id."""
    old = chunks[0]
    edited = old.model_copy(update={"text": "Alerts are now sent by email."})
    vector = next(iter(embedder.embed([edited.text]))).tolist()

    store.upsert(chunks=[edited], vectors=[vector])

    assert store.count() == len(chunks)
    assert edited in store.all_chunks()
    assert old not in store.all_chunks()


def test_a_removed_page_is_no_longer_found(store, embedder):
    """After a page's chunks are deleted, searches never return them."""
    page_ids = {c.id for c in store.all_chunks() if c.doc_id == "authentication"}

    store.delete(page_ids)

    hits = search(store, embedder, "How do I rotate an API key?")

    assert hits
    assert all(h.chunk.doc_id != "authentication" for h in hits)
