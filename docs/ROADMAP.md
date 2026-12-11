# Roadmap

One branch and one pull request per feature.

## 1. Retrieval

- [X] Settings and Markdown chunking
- [X] CI: lint and tests on every pull request
- [X] Chroma store (Docker), with tests that run without Docker
- [X] Ingestion job: repeatable, removes outdated chunks
- [X] Hybrid retriever: BM25 + vectors + rerank
- [X] Retrieval evals: hit@1, hit@5, MRR

## 2. Grounded answers

- [X] LLM client: OpenAI-compatible API, a primary and a fallback model, retries with backoff
- [X] Prompt with the retrieved sources
- [X] Answers: retrieve, prompt, call the LLM, keep only citations to the given sources, and "I don't know" when the sources don't answer
- [X] Answer evals: facts, citations and abstention on the gold questions
- [X] Tracing with Phoenix: retrieval, prompt and LLM call per question, for the app and the eval runs
- [X] LLM-judge faithfulness: a judge model scores each traced answer, shown next to its trace in Phoenix

## 3. Ship (v1)

- [ ] Command line: `beacon ask "question"`; final README; repo goes public

## Next version (v2)

- API: FastAPI `POST /chat`, with streaming
- Docker: an image for the app, so one `docker compose up` runs everything
- Conversations: follow-up questions and history
- MCP: search as tools for AI hosts

## Future work

- Guardrails: prompt-injection tests
- Response caching
