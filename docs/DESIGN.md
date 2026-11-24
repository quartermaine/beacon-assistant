# Beacon Docs Assistant: design

Status: **draft**. Decisions marked *proposed* need the owner's approval.

## Problem
Lumen's support team answers the same questions every day: rate limits, missing events, region changes. The answers are spread over 16 documentation pages. (Lumen and Beacon are fictional.)

## What we are building
An HTTP service that answers support questions **only from the Beacon docs, with citations**, and says it doesn't know when the docs have no answer.

**Users:** support staff and customers (chat API), AI tools (MCP server), and developers (evals and traces).

**Out of scope:** user accounts and login, editing docs, languages other than English, model training.

## System

```mermaid
flowchart LR
    subgraph Offline
        DOCS[Markdown docs] --> ING[Ingestion job<br/>chunk, embed]
    end
    ING -->|write| DB[(Chroma server<br/>Docker)]
    subgraph Online
        U[Client] -->|POST /chat, SSE| API[FastAPI]
        API --> AS[Assistant<br/>history, budget, citations]
        AS --> R[Retriever<br/>BM25 + vectors + rerank]
        H[MCP host] --> MCP[MCP server] --> R
        AS -->|retry, fallback| LLM[LLM provider]
    end
    R -->|read| DB
    EV[Evals] -.-> R
    EV -.-> AS
    API -.->|traces| PH[Phoenix]
```

### One question, step by step
1. A client sends a question to `POST /chat`.
2. The retriever finds candidates by keyword (BM25) and by meaning (vectors), merges the two lists, and reranks them.
3. The assistant builds a prompt from the best chunks, within a token budget.
4. The LLM answers. Citations are checked against the chunks it was given.
5. The answer is streamed back, and a trace records each step.

### Components
| File | Responsibility | Must not |
|---|---|---|
| `config.py` | settings from the environment | contain logic |
| `chunking.py` | Markdown to chunks | know about storage |
| `store.py` | the only code that uses Chroma | embed or rank |
| `ingest.py` | docs to chunks to vectors to store | search |
| `retriever.py` | search and rerank | ingest |
| assistant, API, MCP | designed at their milestone | use Chroma directly |

## Requirements
| # | Requirement | Measured by |
|---|---|---|
| F1 | Answers come from the docs and cite them | citation check, faithfulness eval |
| F2 | Unanswerable questions are declined | abstention eval |
| F3 | Follow-up questions work | `data/conversations.jsonl` |
| F4 | Ingestion can be repeated; removed content disappears | tests |
| N1 | Retrieval quality | hit@1 at least 0.89, hit@5 at least 0.95 *(proposed)* |
| N2 | Answer quality | facts at least 0.85, faithfulness at least 0.95, abstention 1.0 *(proposed)* |
| N3 | p95 latency to first token under 3 s *(proposed)* | traces |
| N4 | A provider outage leads to a fallback or a clear error | tests |
| N5 | Every request has a trace with tokens and timings | Phoenix |
| N6 | No secrets in git; the service starts with one command | CI, Docker Compose |

The quality gates use 23 gold questions: 19 answerable, 3 unanswerable and 1 small talk. That is a small set, so one question moves hit@1 by about 0.05.

## Decisions
| # | Decision | Why | Status |
|---|---|---|---|
| D1 | Chunk by heading section, with `markdown-it-py` | sections are short (48 words on average) | done |
| D2 | Pydantic models, no dataclasses | validation and JSON | accepted |
| D3 | Chroma server in Docker; temporary local client in tests | several processes read and write | *proposed* |
| D4 | `Store` receives its Chroma client | tests and production differ only in the client | *proposed* |
| D5 | Hybrid search with reranking | best hit@1 in earlier measurements (0.95, vectors alone 0.89) | *proposed* |
| D6 | BM25 index built in memory from the store at startup | small corpus; needs a restart after ingestion | *proposed* |
| D7 | Phoenix for tracing | local, open source, OpenTelemetry | *proposed* |

## Known risks
- **Small corpus and eval set:** scores can change by chance. Compare individual questions, not only averages.
- **Free LLM tiers:** rate limits. Use retries, a fallback model and small eval runs.
- **Prompt injection through docs or questions:** treat sources as untrusted; tested in milestone 5.
