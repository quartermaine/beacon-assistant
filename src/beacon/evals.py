"""Retrieval evals: measure how well each search mode finds the right page.

Every gold question in data/evals.jsonl lists the pages that answer it. Each search
mode (keyword, vector and the full hybrid search) is asked every answerable question,
and its top 5 pages are scored:

- hit@1: share of questions where a relevant page comes first
- hit@5: share of questions with a relevant page in the top 5
- MRR: mean reciprocal rank, 1 / the position of the first relevant page

The scores are printed as a table and saved to evals/retrieval.json, with the models
that produced them, so runs can be compared. The gold set is small (19 answerable
questions), so one question changes hit@1 by about 0.05.

Run it after the docs, the chunking or the search change (Chroma must be running):
    uv run python -m beacon.evals
"""

import json
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from beacon.config import ROOT, Settings
from beacon.retriever import load_retriever

RESULTS_PATH = ROOT / "evals" / "retrieval.json"

# A search for the evals: (question, k) -> the page ids of its results, best first.
# Comparing pages, not chunks, means any section of a relevant page counts.
Search = Callable[[str, int], list[str]]


class EvalQuestion(BaseModel):
    """One gold question from data/evals.jsonl, with the pages that answer it.

    Unanswerable questions and small talk have no relevant pages.
    """

    id: str
    kind: str
    question: str
    relevant_docs: list[str]
    facts: list[str]


class Report(BaseModel):
    """The scores of one search mode over all questions. Each score is between 0 and 1."""

    mode: str
    questions: int
    hit_at_1: float
    hit_at_5: float
    mrr: float
    misses: list[str]  # ids of the questions without a relevant page in the top 5


def load_questions(path: Path) -> list[EvalQuestion]:
    """Read the gold questions, one JSON object per line.

    Questions without a relevant page cannot be scored for retrieval, so they are
    left out.
    """

    lines = path.read_text().splitlines()

    questions = [
        EvalQuestion.model_validate_json(line) for line in lines if line.strip()
    ]

    return [q for q in questions if q.relevant_docs]


def reciprocal_rank(doc_ids: list[str], relevant: list[str]) -> float:
    """Return 1 / rank of the first relevant page, or 0 if there is none.

    The first result has rank 1, so a relevant page at the top scores 1, second
    scores 0.5, third 0.33, and so on.
    """

    for rank, doc_id in enumerate(doc_ids, start=1):
        if doc_id in relevant:
            return 1 / rank
    return 0.0


def evaluate(mode: str, search: Search, questions: list[EvalQuestion]) -> Report:
    """Ask every question, score the top 5 results, and average the scores.

    A question is a miss when no relevant page is in its top 5.
    """

    hits_at_1, hits_at_5, rr_total = 0, 0, 0.0
    misses = []

    for q in questions:
        doc_ids = search(q.question, 5)

        first_ok = bool(doc_ids) and doc_ids[0] in q.relevant_docs
        any_ok = any(d in q.relevant_docs for d in doc_ids)

        if first_ok:
            hits_at_1 += 1
        if any_ok:
            hits_at_5 += 1

        rr_total += reciprocal_rank(doc_ids, q.relevant_docs)
        if not any_ok:
            misses.append(q.id)

    n = len(questions)
    return Report(
        mode=mode,
        questions=n,
        hit_at_1=hits_at_1 / n,
        hit_at_5=hits_at_5 / n,
        mrr=rr_total / n,
        misses=misses,
    )


def main() -> None:
    """Score keyword, vector and full search, print a table and save the results."""

    settings = Settings()
    retriever = load_retriever(settings)
    questions = load_questions(settings.evals_path)

    modes: dict[str, Search] = {
        "keyword": lambda q, k: [c.doc_id for c in retriever.keyword_search(q, k)],
        "vector": lambda q, k: [c.doc_id for c in retriever.vector_search(q, k)],
        "full": lambda q, k: [h.chunk.doc_id for h in retriever.search(q, k)],
    }

    reports = [evaluate(mode, search, questions) for mode, search in modes.items()]
    for report in reports:
        print(
            f"{report.mode:<8} hit@1 {report.hit_at_1:.2f}  "
            f"hit@5 {report.hit_at_5:.2f}  MRR {report.mrr:.2f}  "
            f"misses {report.misses}"
        )

    results = {
        "embed_model": settings.embed_model,
        "rerank_model": settings.rerank_model,
        "reports": [r.model_dump() for r in reports],
    }
    RESULTS_PATH.parent.mkdir(exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
