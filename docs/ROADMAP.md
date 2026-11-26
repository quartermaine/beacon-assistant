# Roadmap

One branch and one pull request per feature.

## 1. Retrieval

- [X] Settings and Markdown chunking
- [X] CI: lint and tests on every pull request
- [X] Chroma store (Docker), with tests that run without Docker
- [X] Ingestion job: repeatable, removes outdated chunks
- [X] Hybrid retriever: BM25 + vectors + rerank
- [X] Retrieval evals: hit@1, hit@5, MRR

## Later

2. **Grounded answers:** citations, "I don't know", tracing
3. **Conversations:** follow-ups and history
4. **MCP:** search as tools for AI hosts
5. **Evals and guardrails:** quality checks, injection tests
6. **Ship:** streaming API, fallbacks, caching, Docker
