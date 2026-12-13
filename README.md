# Beacon Docs Assistant

A support assistant that answers questions about **Beacon**, a fictional analytics product, from its 16 documentation pages. Every answer cites the sections it comes from, and the assistant says "I don't know" when the docs don't cover a question. Retrieval and answers are measured with evals and can be inspected as traces in Phoenix.

## What's inside

- **Ingestion:** splits the Markdown docs into one chunk per heading section, embeds them and stores them in Chroma. It can be run again: changed sections are replaced, removed ones are deleted.
- **Hybrid retrieval:** keyword search (BM25) and vector search, merged with reciprocal rank fusion and reranked by a cross-encoder.
- **Grounded answers:** the LLM gets the top 5 chunks and must cite them as `[page#n]`. Citations are checked in code, and an answer with no valid citation becomes "I don't know".
- **LLM client:** any OpenAI-compatible provider (Gemini, OpenRouter, Ollama), with retries, backoff and a fallback model. Free tiers are enough.
- **Evaluation:** retrieval evals (hit@1, hit@5, MRR), answer evals (facts, citations, abstention) and an LLM judge for faithfulness, all on 23 gold questions.
- **Tracing:** each answer is a trace in [Phoenix](https://github.com/Arize-ai/phoenix), with the retrieved chunks, the prompt, the LLM call and its tokens. Eval runs add the judge's verdict to each trace.

## How it works

```mermaid
flowchart TD
    subgraph ingestion["Ingestion (once, and when the docs change)"]
        D[Docs] --> CH[Split into chunks<br/>one per heading]
        CH --> EM[Embed]
    end
    EM -->|write| DB[(Chroma)]

    subgraph answering["Answering a question"]
        Q([Question]) --> R[Retrieval<br/>BM25 + vectors, merged]
        R --> RR[Rerank<br/>keep the top 5 chunks]
        RR --> P[Prompt<br/>question + chunks]
        P --> L[LLM<br/>Gemini, fallback OpenRouter]
        L --> C{Valid citations?}
        C -->|yes| A([Answer with citations])
        C -->|no| N([I don't know])
    end
    R -->|search| DB

    subgraph quality["Evaluation and tracing"]
        EV[Evals<br/>retrieval and answers]
        J[LLM judge<br/>faithfulness]
        PH[Phoenix<br/>traces and verdicts]
    end
    answering -.-> quality
```

1. **Ingestion** runs once before the first question, and again when the docs change. It turns each heading section into a chunk with an id such as `rate-limits#1`, embeds it with `bge-small-en-v1.5` and writes it to Chroma.
2. **Retrieval and rerank** run two searches that cover each other's gaps. BM25 finds exact identifiers such as `BCN-2002`, and vector search finds the same meaning in other words ("change my secret token" finds "rotating keys"). The two lists are merged and the best 5 chunks are picked by a cross-encoder.
3. **The prompt** wraps each chunk in a `<source id="...">` tag and asks the model to cite the id after each claim, or to reply "I don't know" when the sources don't answer. The sources are treated as documentation, not instructions.
4. **The check** removes citations to chunks the model was not given and splits grouped ones (`[a#1, b#2]`). If no valid citation is left, the answer becomes "I don't know".
5. **Evaluation and tracing** score retrieval and answers on the gold questions, and record every answer as a trace in Phoenix, with the LLM judge's verdict added in eval runs.

The design, the requirements and the decisions behind them are in [docs/DESIGN.md](docs/DESIGN.md).

## Results

All scores use the gold questions in [data/evals.jsonl](data/evals.jsonl): 19 answerable, 3 unanswerable and 1 small talk.

**Retrieval**, top 5 pages ([evals/retrieval.json](evals/retrieval.json)):

| Search | hit@1 | hit@5 | MRR |
|---|---|---|---|
| Keyword (BM25) | 0.84 | 0.95 | 0.89 |
| Vector | 0.89 | 1.00 | 0.94 |
| **Full (hybrid + rerank)** | **0.95** | **1.00** | **0.97** |

**Answers**, with `gemini-3.5-flash-lite` ([evals/answers.json](evals/answers.json)):

| Score | Value | Meaning |
|---|---|---|
| Facts | 0.95 | share of the expected facts found in the answers |
| Citations | 0.95 | answers that cite a relevant page |
| Abstention | 1.00 | unanswerable questions that got "I don't know" |
| False abstentions | 0.05 | answerable questions that got "I don't know" (1 of 19) |
| Faithfulness | 1.00 | answers the LLM judge found supported by their sources (18 judged) |

One run costs about 17,700 tokens for the answers and 12,400 for the judge.

**Limits:**
- 19 answerable questions is a small set: one question moves a score by about 0.05.
- Facts are checked by string matching, so a correct answer in other words can fail (one run wrote "72-hour" for "72 hours").
- The judge is the same model as the assistant and may share its blind spots. Faithfulness 1.00 means it found no unsupported claim in this run. A test checks that it does reject a made-up answer.
- The one false abstention (q15, a Team plan rate-limit question) needs facts from three pages, and the model answers "I don't know".

Tests fail if full search drops below hit@1 0.89 or hit@5 0.95, so a change that makes search worse fails CI.

## Quick start

Requires [uv](https://docs.astral.sh/uv/), Docker, and a free API key from [Google AI Studio](https://aistudio.google.com/apikey) (Gemini) and, for the fallback, from [OpenRouter](https://openrouter.ai/keys).

```bash
uv sync
cp .env.example .env                    # add GEMINI_API_KEY and OPENROUTER_API_KEY
docker compose up -d                    # Chroma on localhost:8001, Phoenix on localhost:6006
uv run python -m beacon.ingest          # fill the store (79 chunks)
uv run python -m beacon.evals           # retrieval scores
uv run python -m beacon.answer_evals    # answer scores and the judge (about 40 LLM calls)
```

Open http://localhost:6006 to see the traces of the last run, with a `faithfulness` label on each judged answer.

Ask a question from Python:

```bash
uv run python -c "
from beacon.answer import load_assistant
from beacon.config import Settings
print(load_assistant(Settings()).answer('What is the rate limit on the Team plan?').text)"
```

Every setting can be changed with a `BEACON_*` environment variable or in `.env`, for example `BEACON_K=3` or `BEACON_LLM_PRIMARY=ollama:qwen3:4b`. Tracing is off when `BEACON_PHOENIX_URL` is not set. See [src/beacon/config.py](src/beacon/config.py).

Stop the services with `docker compose stop`. The data is kept in Docker volumes.

## Development

```bash
uv run pre-commit install   # hooks on commit and on push
uv run pytest               # 51 tests; the 7 live ones are skipped without API keys
uv run ruff check
```

The tests use the real docs, embedding model and reranker, with a temporary local Chroma database, so they need no Docker. Live tests call the real LLM; no LLM is mocked. The first run downloads the embedding and reranking models (about 150 MB).

**Workflow:** one branch and one pull request per feature, squash-merged into `main`. The [roadmap](docs/ROADMAP.md) lists the features in order, and [DESIGN.md](docs/DESIGN.md) records the decisions.

- **Pre-commit hooks** ([.pre-commit-config.yaml](.pre-commit-config.yaml)): ruff lint and format, whitespace and end-of-file fixes, YAML and TOML checks, private-key detection, no commits to `main`, and the test suite before each push.
- **CI** ([.github/workflows/ci.yaml](.github/workflows/ci.yaml)): every pull request and every push to `main` runs lint, the format check and the tests in GitHub Actions.
- **Pull requests:** the [`/pr` skill](.claude/skills/pr/SKILL.md) for [Claude Code](https://claude.com/claude-code) checks the branch, runs lint and tests, reads the diff and fills in the [PR template](.github/pull_request_template.md). It shows the draft and waits for approval before opening the PR.

## Project layout

```
src/beacon/
├── config.py        settings
├── chunking.py      Markdown to chunks
├── store.py         Chroma access (the only module that uses chromadb)
├── ingest.py        ingestion job
├── retriever.py     hybrid search
├── llm.py           LLM client: retries and fallback
├── prompt.py        system prompt and sources
├── answer.py        the assistant: retrieve, prompt, answer, check citations
├── tracing.py       Phoenix tracing
├── evals.py         retrieval evals
├── answer_evals.py  answer evals
└── judge.py         LLM judge for faithfulness
data/                docs, gold questions and conversations (for v2)
evals/               the latest eval results
docs/                design and roadmap
tests/               one test file per module
```

## License

[MIT](LICENSE). [`.claude/skills/pr/SKILL.md`](.claude/skills/pr/SKILL.md) is adapted from a CC BY-SA 4.0 original and keeps that license.
