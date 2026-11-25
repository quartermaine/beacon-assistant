"""Vector store for document chunks. This is the only module that imports chromadb."""

import chromadb
from chromadb.api import ClientAPI
from pydantic import BaseModel, ConfigDict

from beacon.chunking import Chunk
from beacon.config import Settings


class SearchHit(BaseModel):
    """A chunk found by a search, with its cosine similarity. A higher score is better."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk: Chunk
    score: float


class Store:
    """Stores chunks with their vectors in one Chroma collection.

    Vectors are computed by the caller, and compared by cosine distance.
    """

    def __init__(self, client: ClientAPI, collection: str, embed_model: str):
        """Open the collection, or create it if it doesn't exist.

        Raises:
            ValueError: if the collection was built with a different embedding model.
        """

        self._collection = client.get_or_create_collection(
            name=collection,
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
            metadata={  # only written when the collection is first created
                "embedding_model": embed_model,
                "description": "Chroma collection",
            },
        )

        embedding_model = self._collection.metadata.get("embedding_model")

        if embed_model != embedding_model:
            raise ValueError(
                f"Collection {collection} was built with {embedding_model}, but embed_model is {embed_model}"
            )

    def count(self) -> int:
        """Return the number of stored chunks."""

        return self._collection.count()

    def ids(self) -> set[str]:
        """Return the ids of all stored chunks."""

        result = self._collection.get(include=[])

        return set(result.get("ids"))

    def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        """Add chunks, replacing those with the same id. vectors[i] belongs to chunks[i]."""

        self._collection.upsert(
            ids=[c.id for c in chunks],
            embeddings=vectors,
            documents=[c.text for c in chunks],
            metadatas=[{"doc_id": c.doc_id, "heading": c.heading} for c in chunks],
        )

    def delete(self, ids: set[str]) -> None:
        """Delete the chunks with these ids. Does nothing if ids is empty."""

        if not ids:
            return
        self._collection.delete(ids=list(ids))

    def all_chunks(self) -> list[Chunk]:
        """Return all stored chunks."""

        results = self._collection.get(include=["documents", "metadatas"])

        return [
            _to_chunk(cid, text, meta)
            for cid, text, meta in zip(
                results["ids"], results["documents"], results["metadatas"], strict=True
            )
        ]

    def query(self, vector: list[float], k: int) -> list[SearchHit]:
        """Return up to k chunks nearest to the vector, best first."""

        results = self._collection.query(
            query_embeddings=[vector],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )

        return [
            SearchHit(chunk=_to_chunk(cid, text, meta), score=1 - distance)
            for cid, text, meta, distance in zip(
                results["ids"][0],
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
                strict=True,
            )
        ]


def connect(settings: Settings) -> Store:
    """Open the store on the Chroma server from the settings."""

    client = chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)

    return Store(
        client=client, collection=settings.collection, embed_model=settings.embed_model
    )


def _to_chunk(chunk_id: str, text: str, metadata: dict) -> Chunk:
    """Build a Chunk from a Chroma id, document and metadata."""

    return Chunk(id=chunk_id, text=text, **metadata)
