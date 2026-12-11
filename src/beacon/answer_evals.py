"""Answer evals: ask every gold question end to end and score the answers.

Each question in data/evals.jsonl goes through the assistant (retrieval, prompt, LLM
and the citation check). Answerable questions list the facts a good answer contains
and the pages that answer them. The others (unanswerable questions and small talk)
must get "I don't know".

- facts: mean share of the gold facts found in the answers to answerable questions
- citations: share of answerable questions with a citation from a relevant page
- abstention: share of the other questions that correctly got "I don't know"
- false abstentions: share of answerable questions that wrongly got "I don't know"

The scores, the models, and every question's answer are saved to evals/answers.json,
so runs can be compared and failures read. One run makes one LLM call per question
(23), which fits the free tiers.

Run it after the prompt, the answer checks or the model change (Chroma must be running):
    uv run python -m beacon.answer_evals
"""

import json
from pathlib import Path

from pydantic import BaseModel

from beacon.answer import Answer, load_assistant
from beacon.config import ROOT, Settings
from beacon.evals import EvalQuestion
from beacon.judge import Verdict, annotate, judge
from beacon.llm import LLM
from beacon.tracing import setup_tracing

RESULTS_PATH = ROOT / "evals" / "answers.json"


class QuestionResult(BaseModel):
    """How the assistant did on one gold question."""

    id: str
    answerable: bool  # True if the question has relevant pages
    abstained: bool
    facts_found: float  # share of the gold facts in the answer (1.0 if none are listed)
    cites_relevant: bool  # a citation comes from a relevant page
    correct: (
        bool  # answered with all facts and a relevant citation, or rightly abstained
    )
    answer: str
    citations: list[str]
    tokens: int  # input + output tokens of the LLM call
    latency_s: float
    raw_answer: str  # the model's reply before the citation checks
    faithful: bool | None = None  # the judge's verdict; None if not judged (abstained)
    judge_reason: str | None = None
    judge_tokens: int = 0  # input + output tokens of the judge call


class AnswerReport(BaseModel):
    """The scores over all gold questions. Each score is between 0 and 1."""

    questions: int
    facts: float
    citations: float
    abstention: float
    false_abstentions: float
    tokens: int  # total over all questions
    failures: list[str]  # ids of the questions that were not correct
    faithfulness: float | None = None  # share of answers the judge found faithful
    judge_tokens: int = 0  # total over all judged answers


def load_all_questions(path: Path) -> list[EvalQuestion]:
    """Read every gold question, including the ones without a relevant page.

    The retrieval evals leave those out, but here they matter: the assistant must
    say "I don't know" to them.
    """
    lines = path.read_text().splitlines()
    return [EvalQuestion.model_validate_json(line) for line in lines if line.strip()]


def facts_found(text: str, facts: list[str]) -> float:
    """Return the share of the facts that appear in the text, ignoring case.

    A question with no facts listed scores 1.0: there is nothing to miss.
    """
    if not facts:
        return 1.0
    text_lower = text.lower()
    found_count = sum(fact.lower() in text_lower for fact in facts)
    return found_count / len(facts)


def cites_relevant(citations: list[str], relevant_docs: list[str]) -> bool:
    """Return True if a citation comes from one of the relevant pages.

    A citation is a chunk id like "rate-limits#1": its page is the part before "#".
    """
    return any(citation.split("#")[0] in relevant_docs for citation in citations)


def score(
    question: EvalQuestion, answer: Answer, verdict: Verdict | None = None
) -> QuestionResult:
    """Score one answer against its gold question.

    An answerable question is correct only if the assistant answered (did not
    abstain), every gold fact is in the answer, and a citation comes from a relevant
    page. Any other question is correct only if the assistant said "I don't know".
    """
    answerable = bool(question.relevant_docs)
    found = facts_found(answer.text, question.facts)
    relevant = cites_relevant(answer.citations, question.relevant_docs)
    if answerable:
        correct = not answer.abstained and found == 1.0 and relevant
    else:
        correct = answer.abstained

    return QuestionResult(
        id=question.id,
        answerable=answerable,
        abstained=answer.abstained,
        facts_found=found,
        cites_relevant=relevant,
        correct=correct,
        answer=answer.text,
        citations=answer.citations,
        tokens=answer.raw.input_tokens + answer.raw.output_tokens,
        latency_s=answer.raw.latency_s,
        raw_answer=answer.raw.text,
        faithful=verdict.faithful if verdict else None,
        judge_reason=verdict.reason if verdict else None,
        judge_tokens=verdict.tokens if verdict else 0,
    )


def summarize(results: list[QuestionResult]) -> AnswerReport:
    """Average the results into one report.

    facts, citations and false_abstentions are averaged over the answerable
    questions, and abstention over the others, so each score answers one question:
    are the answers complete, are they cited, does it refuse too often, and does it
    refuse when it should.
    """
    answerable = [r for r in results if r.answerable]
    others = [r for r in results if not r.answerable]
    facts = sum(r.facts_found for r in answerable) / len(answerable)
    citations = sum(r.cites_relevant for r in answerable) / len(answerable)
    false_abstentions = sum(r.abstained for r in answerable) / len(answerable)
    abstention = sum(r.abstained for r in others) / len(others)
    tokens = sum(r.tokens for r in results)
    failures = [r.id for r in results if not r.correct]
    judged = [r for r in results if r.faithful is not None]
    if judged:
        faithfulness = sum(r.faithful for r in judged) / len(judged)
    else:
        faithfulness = None
    return AnswerReport(
        questions=len(results),
        facts=facts,
        citations=citations,
        abstention=abstention,
        false_abstentions=false_abstentions,
        tokens=tokens,
        failures=failures,
        faithfulness=faithfulness,
        judge_tokens=sum(r.judge_tokens for r in results),
    )


def main() -> None:
    """Ask every gold question, print the scores and save everything.

    The questions are asked one after the other (23 LLM calls), and every answer
    that is not "I don't know" is checked by the LLM judge (about 19 more calls).
    The scores, the models used and every question's answer go to evals/answers.json,
    so a failure can be read there, and runs before and after a change can be compared.
    """
    settings = Settings()
    tracing = setup_tracing(settings)
    print(f"tracing: {'on' if tracing else 'off'}")
    assistant = load_assistant(settings)
    questions = load_all_questions(settings.evals_path)

    judge_llm = LLM(settings)
    results = []
    for q in questions:
        answer = assistant.answer(q.question)
        verdict = None
        if not answer.abstained:  # "I don't know" makes no claims to check
            verdict = judge(judge_llm, q.question, answer.chunks, answer.text)
            if tracing and answer.span_id:
                try:
                    annotate(settings, answer.span_id, verdict)
                except Exception as error:
                    print(f"warning: could not annotate {q.id}: {error}")
        results.append(score(q, answer, verdict))
    report = summarize(results)

    print(f"facts {report.facts:.2f}  citations {report.citations:.2f}")
    print(
        f"abstention {report.abstention:.2f}  false_abstentions {report.false_abstentions:.2f}"
    )
    if report.faithfulness is not None:
        print(f"faithfulness {report.faithfulness:.2f} (LLM judge)")
    print(f"total tokens: {report.tokens} (answers) + {report.judge_tokens} (judge)")
    print(f"failures: {report.failures}")

    results_file = {
        "llm_primary": settings.llm_primary,
        "llm_fallback": settings.llm_fallback,
        "report": report.model_dump(),
        "results": [r.model_dump() for r in results],
    }
    RESULTS_PATH.parent.mkdir(exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(results_file, indent=2) + "\n")


if __name__ == "__main__":
    main()
