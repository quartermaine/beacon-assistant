"""Hybrid retriever: find the chunks that best answer a question.

Two searches complement each other. Keyword search (BM25) finds exact words such as
error codes, and vector search finds the same meaning in other words. Their results
are merged with reciprocal rank fusion, and a cross-encoder reranks the merged list.

The retriever only reads the store. Run the ingestion job to change it.
"""

import collections
import re

from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder
from rank_bm25 import BM25Okapi

from beacon.chunking import Chunk
from beacon.config import Settings
from beacon.store import SearchHit, Store, connect


def tokenize(text: str) -> list[str]:
    """Split text into lowercase words for keyword search.

    Punctuation is dropped, but identifiers such as "BCN-4292" or "quota.warning"
    stay in one piece, so they can be matched exactly.
    """
    lower_text = text.lower()
    pattern = r"[a-z0-9]+(?:[-_.][a-z0-9]+)*"

    return re.findall(pattern, lower_text)


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Merge several rankings of ids into one, best first.

    Each id scores 1 / (k + rank) in every ranking it appears in, with rank starting
    at 1. Only positions count, not the original scores, so rankings with different
    score scales can be merged. Ids found by several rankings rise to the top.
    """
    scores = collections.defaultdict(float)

    for lst in rankings:
        for rank, item_id in enumerate(lst, start=1):
            scores[item_id] += 1 / (k + rank)

    return sorted(scores, key=scores.get, reverse=True)


class Retriever:
    """Searches the chunks of a store by words and by meaning, and reranks the results.

    The keyword index is built in memory from the store's chunks when the retriever is
    created. After an ingestion, create a new Retriever to see the changes.
    """

    def __init__(
        self, store: Store, embedder: TextEmbedding, reranker: TextCrossEncoder
    ):
        """Load the chunks from the store, and build the keyword index.

        The chunk vectors are already in the store, so nothing is embedded again.

        Raises:
            ValueError: if the store is empty.
        """
        self._store = store
        self._embedder = embedder
        self._reranker = reranker

        chunks = store.all_chunks()

        if not chunks:
            raise ValueError(
                "The store is empty. Run the ingestion first: uv run python -m beacon.ingest"
            )

        self._chunks = {chunk.id: chunk for chunk in chunks}
        self._bm25 = BM25Okapi(corpus=[tokenize(chunk.text) for chunk in chunks])

    def keyword_search(self, question: str, k: int) -> list[Chunk]:
        """Return up to k chunks that best match the words of the question, best first.

        Only chunks that share at least one word with the question are returned, so
        the result can be shorter than k, or empty.
        """
        scores = self._bm25.get_scores(tokenize(question))

        pairs = zip(scores, self._chunks.values(), strict=True)

        sorted_pairs = sorted(pairs, key=lambda pair: pair[0], reverse=True)

        return [chunk for score, chunk in sorted_pairs[:k] if score > 0]

    def vector_search(self, question: str, k: int) -> list[Chunk]:
        """Return the k chunks closest in meaning to the question, best first."""
        vector = next(iter(self._embedder.query_embed(question))).tolist()

        hits = self._store.query(vector, k)

        return [hit.chunk for hit in hits]

    def search(self, question: str, k: int, candidates: int = 20) -> list[SearchHit]:
        """Return the k chunks that best answer the question, best first.

        Both searches return `candidates` chunks each. The merged list is reranked by
        the cross-encoder, which reads the question and each chunk together, and the
        hits carry its scores. A higher score is better.
        """

        keyword_ids = [
            c.id for c in self.keyword_search(question=question, k=candidates)
        ]
        vector_ids = [c.id for c in self.vector_search(question=question, k=candidates)]

        merged_ids = rrf([keyword_ids, vector_ids])[: max(candidates, k)]

        pool = [self._chunks[cid] for cid in merged_ids]

        scores = self._reranker.rerank(query=question, documents=[c.text for c in pool])

        hits = [SearchHit(chunk=c, score=s) for c, s in zip(pool, scores, strict=True)]

        return sorted(hits, key=lambda hit: hit.score, reverse=True)[:k]


def load_retriever(settings: Settings) -> Retriever:
    """Create a Retriever on the Chroma server, with the models from the settings.

    Loading the models takes a few seconds, so create it once and reuse it.
    """

    return Retriever(
        connect(settings),
        embedder=TextEmbedding(settings.embed_model),
        reranker=TextCrossEncoder(settings.rerank_model),
    )
