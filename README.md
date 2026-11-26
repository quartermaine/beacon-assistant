# Beacon Docs Assistant

A support assistant that answers questions about **Beacon**, a fictional analytics product, from its 16 documentation pages. The goal is answers that cite their sources and say "I don't know" when the docs don't cover a question.

**Status:** milestone 1, retrieval, is done. Answer generation comes next; see the [roadmap](docs/ROADMAP.md).

## How it works

```mermaid
flowchart LR
    D[Markdown docs] --> I[Ingestion job<br/>chunk, embed]
    I --> C[(Chroma<br/>Docker)]
    Q[Question] --> R[Retriever]
    C --> R
    R --> K[BM25<br/>exact words]
    R --> V[Vectors<br/>meaning]
    K --> F[RRF merge]
    V --> F
    F --> X[Cross-encoder<br/>rerank]
    X --> A[Top k chunks]
```

1. **Ingestion** splits each page into one chunk per heading section, embeds the chunks and stores them in Chroma. It is safe to run again: changed sections are replaced, and removed ones are deleted.
2. **Search** runs two searches that cover each other's gaps. BM25 finds exact identifiers such as `BCN-2002`, and vector search finds the same meaning in other words ("change my secret token" finds "rotating keys"). Reciprocal rank fusion merges them, and a cross-encoder reranks the result.

The design and its decisions are in [docs/DESIGN.md](docs/DESIGN.md).

## Results

Measured on the 19 answerable gold questions in `data/evals.jsonl`, with the top 5 pages of each search ([evals/retrieval.json](evals/retrieval.json)):

| Search | hit@1 | hit@5 | MRR |
|---|---|---|---|
| Keyword (BM25) | 0.84 | 0.95 | 0.89 |
| Vector | 0.89 | 1.00 | 0.94 |
| **Full (hybrid + rerank)** | **0.95** | **1.00** | **0.97** |

hit@1 is the share of questions with a relevant page first; MRR is the mean of 1 / the position of the first relevant page. A test fails if the full search drops below hit@1 0.89 or hit@5 0.95, so a change that makes search worse fails CI.

**Limits:** 19 questions is a small set, so one question moves hit@1 by about 0.05. The only full-search miss at the top (the Team plan rate limit) returns a changelog entry that does contain the answer; the gold data lists only the rate-limits page.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync
docker compose up -d                  # Chroma on localhost:8001
uv run python -m beacon.ingest        # fill the store (79 chunks)
uv run python -m beacon.evals         # score the search modes
```

Settings can be changed with `BEACON_*` environment variables, for example `BEACON_CHROMA_PORT=8002`. See `src/beacon/config.py`.

Stop Chroma with `docker compose stop`; the data is kept in a Docker volume.

## Development

```bash
uv run pre-commit install   # ruff on commit, tests on push
uv run pytest               # 26 tests, no Docker needed
uv run ruff check
```

The tests use the real docs, embedding model and reranker, with a temporary local Chroma database. The first run downloads the models.

Every pull request runs lint, format and tests in GitHub Actions.

## Project layout

```
src/beacon/
├── config.py      settings
├── chunking.py    Markdown to chunks
├── store.py       Chroma access (the only module that uses chromadb)
├── ingest.py      ingestion job
├── retriever.py   hybrid search
└── evals.py       retrieval evals
data/              docs and gold questions
docs/              design and roadmap
tests/             one test file per module
```
