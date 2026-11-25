"""Tests for the ingestion job.

They use copies of real docs and a real Chroma database, both in a temporary folder.
"""

import shutil

import chromadb
import pytest

from beacon.ingest import ingest, load_chunks
from beacon.store import Store

PAGES = ["alerts.md", "authentication.md", "rate-limits.md"]


@pytest.fixture
def docs_dir(tmp_path, settings):
    """Return a folder with copies of three real pages, which a test may change."""
    folder = tmp_path / "docs"
    folder.mkdir()
    for page in PAGES:
        shutil.copy(settings.docs_dir / page, folder)
    return folder


@pytest.fixture
def store(tmp_path, settings) -> Store:
    """Return an empty store."""
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    return Store(client, "beacon", settings.embed_model)


class BrokenEmbedder:
    """An embedder that always fails, to simulate a crash."""

    def embed(self, texts):
        """Raise an error instead of returning vectors."""
        raise RuntimeError("embedding failed")


def test_ingesting_twice_stores_every_chunk_once(store, embedder, docs_dir):
    """Running the job again must not create duplicates."""
    ingest(store=store, embedder=embedder, docs_dir=docs_dir)
    count = ingest(store=store, embedder=embedder, docs_dir=docs_dir)

    expected = load_chunks(docs_dir=docs_dir)

    assert store.ids() == {c.id for c in expected}
    assert count == len(expected)


def test_a_deleted_page_disappears_and_the_others_stay(store, embedder, docs_dir):
    """Only the chunks of the deleted page are removed."""
    ingest(store=store, embedder=embedder, docs_dir=docs_dir)

    (docs_dir / "alerts.md").unlink()

    ingest(store=store, embedder=embedder, docs_dir=docs_dir)

    pages = {c.doc_id for c in store.all_chunks()}

    assert pages == {"authentication", "rate-limits"}


def test_an_edited_page_is_updated(store, embedder, docs_dir):
    """An edited page has only its new sections, and none of the old ones."""
    ingest(store=store, embedder=embedder, docs_dir=docs_dir)

    (docs_dir / "alerts.md").write_text("# Alerts\n\nNew text.")

    ingest(store=store, embedder=embedder, docs_dir=docs_dir)

    texts = [c.text for c in store.all_chunks() if c.doc_id == "alerts"]

    assert texts == ["Alerts\n\nNew text."]


def test_an_empty_folder_is_an_error_and_deletes_nothing(
    store, embedder, docs_dir, tmp_path
):
    """A wrong or empty docs folder must not empty the store."""
    ingest(store=store, embedder=embedder, docs_dir=docs_dir)
    before = store.ids()

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    with pytest.raises(ValueError):
        ingest(store=store, embedder=embedder, docs_dir=empty_dir)

    assert store.ids() == before


def test_a_crash_while_embedding_changes_nothing(store, embedder, docs_dir):
    """If embedding fails, the store still has everything it had before."""
    ingest(store=store, embedder=embedder, docs_dir=docs_dir)
    before = store.all_chunks()

    (docs_dir / "alerts.md").unlink()

    with pytest.raises(RuntimeError):
        ingest(store=store, embedder=BrokenEmbedder(), docs_dir=docs_dir)

    assert store.all_chunks() == before
