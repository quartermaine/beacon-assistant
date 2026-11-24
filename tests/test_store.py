"""Tests for the store, with the real docs in a temporary Chroma database."""

import chromadb
import pytest

from beacon.store import SearchHit, Store


def open_store(path, embed_model) -> Store:
    return Store(chromadb.PersistentClient(path=str(path)), "beacon", embed_model)


@pytest.fixture
def store(tmp_path, settings, chunks, vectors) -> Store:
    """A store that contains all the Beacon docs."""
    store = open_store(tmp_path, settings.embed_model)
    store.upsert(chunks, vectors)
    return store


def search(store, embedder, question, k=3) -> list[SearchHit]:
    vector = next(iter(embedder.query_embed(question))).tolist()
    return store.query(vector, k)


@pytest.mark.usefixtures("store")  # fills tmp_path with the docs
def test_all_docs_survive_a_restart(tmp_path, settings, chunks):

    reopened = open_store(tmp_path, settings.embed_model)

    assert sorted(reopened.all_chunks(), key=lambda c: c.id) == sorted(
        chunks, key=lambda c: c.id
    )


def test_ingesting_the_same_docs_again_adds_nothing(store, chunks, vectors):

    store.upsert(chunks, vectors)

    assert store.count() == len(chunks)


@pytest.mark.usefixtures("store")  # fills tmp_path with the docs
def test_a_store_built_with_another_model_is_rejected(tmp_path):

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
    hits = search(store, embedder, question)
    ids = [h.chunk.id for h in hits]
    scores = [h.score for h in hits]

    assert expected_id in ids
    assert scores == sorted(scores, reverse=True)


def test_an_edited_section_replaces_the_old_text(store, embedder, chunks):

    old = chunks[0]
    edited = old.model_copy(update={"text": "Alerts are now sent by email."})
    vector = next(iter(embedder.embed([edited.text]))).tolist()

    store.upsert(chunks=[edited], vectors=[vector])

    assert store.count() == len(chunks)
    assert edited in store.all_chunks()
    assert old not in store.all_chunks()


def test_a_removed_page_is_no_longer_found(store, embedder):

    page_ids = {c.id for c in store.all_chunks() if c.doc_id == "authentication"}

    store.delete(page_ids)

    hits = search(store, embedder, "How do I rotate an API key?")

    assert hits
    assert all(h.chunk.doc_id != "authentication" for h in hits)
