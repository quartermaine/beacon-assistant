# Beacon Docs Assistant: design

Status: **v1 built.** The API, the app's Docker image and conversations are planned for v2 (see the [roadmap](ROADMAP.md)).

## Problem
Lumen's support team answers the same questions every day: rate limits, missing events, region changes. The answers are spread over 16 documentation pages. (Lumen and Beacon are fictional.)

## What we are building
An assistant that answers support questions **only from the Beacon docs, with citations**, and says it doesn't know when the docs have no answer. Every answer can be measured (evals) and inspected (traces).

**v1** is a Python package with three jobs: ingestion, retrieval evals and answer evals. The assistant is called from Python. **v2** puts it behind an HTTP API with streaming, in a Docker image, and adds follow-up questions.

**Users:** developers in v1 (evals and traces); support staff and customers through the chat API in v2.

**Out of scope:** user accounts and login, editing docs, languages other than English, model training.

## System (v1)

```mermaid
flowchart TD
    subgraph Ingestion["Ingestion (offline)"]
        DOCS[Markdown docs] --> ING[Chunk by heading,<br/>embed]
    end
    ING -->|write| DB[(Chroma server<br/>Docker)]
    Q([Question]) --> R
    subgraph Assistant
        R[Retriever<br/>BM25 + vectors + rerank] --> P[Prompt with<br/>the top 5 chunks]
        P --> LLM[LLM<br/>primary, fallback]
        LLM --> C[Citation check<br/>or I don't know]
    end
    DB -->|read| R
    C --> A([Answer with citations])
    EV[Evals and LLM judge] -.-> R
    EV -.-> C
    C -.->|traces, verdicts| PH[Phoenix<br/>Docker]
```

### One question, step by step
1. The retriever finds candidates by keyword (BM25) and by meaning (vectors), merges the two lists with reciprocal rank fusion, and reranks them with a cross-encoder.
2. The prompt puts the top 5 chunks inside `<source id="...">` tags and asks for an `[id]` citation after each claim, or for "I don't know" when the sources don't answer.
3. The LLM answers. On rate limits and outages the client retries with backoff, then falls back to a second provider.
4. The answer is checked: grouped citations are split, citations to chunks the model was not given are removed, and an answer with no valid citation becomes "I don't know".
5. With tracing on, each step is a span in Phoenix. In eval runs, the LLM judge's verdict is added to the answer's span.

### Components
| File | Responsibility | Must not |
|---|---|---|
| `config.py` | settings from the environment and `.env` | contain logic |
| `chunking.py` | Markdown to chunks | know about storage |
| `store.py` | the only code that uses Chroma | embed or rank |
| `ingest.py` | docs to chunks to vectors to store | search |
| `retriever.py` | search and rerank | ingest |
| `llm.py` | OpenAI-compatible client, retries, fallback | know about prompts |
| `prompt.py` | the system prompt and the sources | call the LLM |
| `answer.py` | retrieve, prompt, call, check citations | use Chroma directly |
| `tracing.py` | Phoenix setup and span attributes | change answers |
| `evals.py`, `answer_evals.py`, `judge.py` | retrieval scores, answer scores, faithfulness | be imported by the assistant |

## Requirements
| # | Requirement | Measured by | v1 result |
|---|---|---|---|
| F1 | Answers come from the docs and cite them | citation check, LLM judge | citations 0.95, faithfulness 1.00 |
| F2 | Unanswerable questions are declined | abstention eval | abstention 1.00 |
| F3 | Follow-up questions work | `data/conversations.jsonl` | v2 |
| F4 | Ingestion can be repeated; removed content disappears | tests | passing |
| N1 | Retrieval quality: hit@1 at least 0.89, hit@5 at least 0.95 | retrieval evals, a test | hit@1 0.95, hit@5 1.00 |
| N2 | Answer quality: facts at least 0.85, faithfulness at least 0.95, abstention 1.0 | answer evals | facts 0.95, faithfulness 1.00, abstention 1.00 |
| N3 | p95 latency to first token under 3 s | traces | v2 (needs streaming); v1 p95 for a full answer is about 12 s on the free tier |
| N4 | A provider outage leads to a fallback or a clear error | tests | passing |
| N5 | Every answer has a trace with tokens and timings | Phoenix | done |
| N6 | No secrets in git; the service starts with one command | pre-commit, CI, Docker Compose | secrets: done; one command: v2 |

The quality gates use 23 gold questions: 19 answerable, 3 unanswerable and 1 small talk. That is a small set, so one question moves a score by about 0.05.

## Decisions
| # | Decision | Why |
|---|---|---|
| D1 | Chunk by heading section, with `markdown-it-py` | sections are short (48 words on average) |
| D2 | Pydantic models, no dataclasses | validation and JSON |
| D3 | Chroma server in Docker; temporary local client in tests | several processes read and write; tests need no Docker |
| D4 | `Store` receives its Chroma client | tests and production differ only in the client |
| D5 | Hybrid search with reranking | best hit@1: 0.95, vectors alone 0.89, BM25 alone 0.84 |
| D6 | BM25 index built in memory from the store at startup | small corpus; needs a restart after ingestion |
| D7 | OpenAI-compatible client for every provider, with a fallback | free tiers have rate limits; no provider lock-in |
| D8 | Citations are checked in code, not trusted | the model can cite ids it was never given |
| D9 | No valid citation means "I don't know" | an uncited answer cannot be checked |
| D10 | Phoenix for tracing, with OpenInference conventions | local, open source, OpenTelemetry |
| D11 | The judge is the same model as the assistant | free tier; treated as a second opinion, not ground truth |

## Known risks
- **Small corpus and eval set:** scores can change by chance. Compare individual questions, not only averages.
- **String matching:** the facts check misses correct answers worded differently ("72-hour" for "72 hours"). The judge covers claims, not wording.
- **Same-model judge:** the judge may share the assistant's blind spots. Faithfulness 1.00 means no unsupported claim was found in this run, not that none can happen.
- **Free LLM tiers:** rate limits and slow answers. Retries, a fallback model and small eval runs keep it usable.
- **Prompt injection through docs or questions:** sources are treated as untrusted; injection tests are future work.
