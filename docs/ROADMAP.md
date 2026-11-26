# Roadmap

One branch and one pull request per feature.

## 1. Retrieval

- [x] Settings and Markdown chunking
- [x] CI: lint and tests on every pull request
- [x] Chroma store (Docker), with tests that run without Docker
- [x] Ingestion job: repeatable, removes outdated chunks
- [x] Hybrid retriever: BM25 + vectors + rerank
- [x] Retrieval evals: hit@1, hit@5, MRR

## 2. Grounded answers

- [ ] LLM client: OpenAI-compatible API, a primary and a fallback model, retries with backoff
- [ ] Prompt with the retrieved sources, within a token budget
- [ ] Answers that cite their sources, and only sources that were given
- [ ] "I don't know" when the sources don't answer the question
- [ ] Answer evals: facts, citations and abstention on the gold questions
- [ ] Tracing with Phoenix: retrieval, prompt and LLM call per question

## Later

3. **Conversations:** follow-ups and history
4. **MCP:** search as tools for AI hosts
5. **Evals and guardrails:** quality checks, injection tests
6. **Ship:** streaming API, fallbacks, caching, Docker
