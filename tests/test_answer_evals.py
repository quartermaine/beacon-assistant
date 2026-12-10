"""Tests for the answer evals.

The scoring is tested on hand-written answers, where the right score can be worked
out by hand, so a bug in the metrics cannot hide behind the LLM's randomness. The
live test asks two real gold questions end to end. The full gold set (23 LLM calls)
is left to `uv run python -m beacon.answer_evals`, to save free-tier quota. Run
only the tests without an LLM with:
    uv run pytest tests/test_answer_evals.py -m "not live"
"""

import pytest

from beacon.answer import Answer, Assistant
from beacon.answer_evals import (
    cites_relevant,
    facts_found,
    load_all_questions,
    score,
    summarize,
)
from beacon.llm import LLM, LLMResult
from beacon.prompt import NO_ANSWER


def make_answer(text: str, citations: list[str]) -> Answer:
    """Return a hand-written answer, as the assistant would build it.

    It is real data, not a fake LLM: the scoring only reads the answer's text,
    citations and token counts, so the tests can choose them exactly.
    """
    raw = LLMResult(
        text=text, model="test", input_tokens=100, output_tokens=20, latency_s=1.0
    )
    abstained = text == NO_ANSWER
    return Answer(
        text=text, citations=citations, abstained=abstained, sources=citations, raw=raw
    )


def test_the_gold_set_has_all_23_questions(settings):
    """Every gold question is scored, including the ones the docs cannot answer.

    Unlike the retrieval evals, the 3 unanswerable questions (q20-q22) and the small
    talk (q23) are kept: saying "I don't know" to them is part of what is measured.
    """
    questions = load_all_questions(settings.evals_path)
    assert len(questions) == 23, f"expected 23 questions, got {len(questions)}"
    no_relevant = [q for q in questions if not q.relevant_docs]
    assert len(no_relevant) == 4, (
        f"expected 4 questions with no relevant docs, got {len(no_relevant)}"
    )
    assert {q.id for q in no_relevant} == {"q20", "q21", "q22", "q23"}, (
        f"unexpected questions with no relevant docs: {[q.id for q in no_relevant]}"
    )


def test_facts_are_found_whatever_their_case():
    """The score is the share of the gold facts in the answer, ignoring case.

    "1 mb" counts as the fact "1 MB", one fact out of two scores 0.5, and a question
    with no facts listed scores 1.0 because there is nothing to miss.
    """
    assert facts_found("Up to 500 events or 1 mb per batch.", ["500", "1 MB"]) == 1.0
    assert facts_found("Up to 500 events per batch.", ["500", "1 MB"]) == 0.5
    assert facts_found("Up to 500 events per batch.", []) == 1.0


def test_a_citation_counts_when_its_page_is_relevant():
    """A citation counts when its page (the part before "#") answers the question.

    Citing the changelog for a rate-limit question is grounded but not relevant,
    so it must not count.
    """
    assert cites_relevant(["rate-limits#1"], ["rate-limits"])
    assert not cites_relevant(["changelog#3"], ["rate-limits"])


def test_an_answer_is_correct_only_with_all_facts_and_a_relevant_citation(settings):
    """An answerable question is correct only if fully answered and well cited.

    q16 asks two things, so it needs both "Enforce SSO" and "Viewer". An answer with
    one of them is incomplete, and "I don't know" to a question the docs answer is a
    false abstention: both fail.
    """
    q16 = next(q for q in load_all_questions(settings.evals_path) if q.id == "q16")
    good_answer = make_answer(
        "Turn on Enforce SSO [sso-and-roles#1]. New users get Viewer [sso-and-roles#2].",
        ["sso-and-roles#1", "sso-and-roles#2"],
    )
    missing_fact = make_answer(
        "Turn on Enforce SSO [sso-and-roles#1].", ["sso-and-roles#1"]
    )
    abstained = make_answer(NO_ANSWER, [])
    assert score(q16, good_answer).correct
    assert not score(q16, missing_fact).correct
    assert not score(q16, abstained).correct


def test_the_report_scores_answers_and_abstentions_separately(settings):
    """Answer scores are averaged over answerable questions, abstention over the rest.

    Of the two answerable questions, q02 is answered well and q01 wrongly gets
    "I don't know": facts, citations and false abstentions are all 0.5. The one
    unanswerable question, q20, rightly abstains: abstention is 1.0. Only q01 fails.
    """
    questions = {q.id: q for q in load_all_questions(settings.evals_path)}
    results = [
        score(
            questions["q02"],
            make_answer("Up to 500 events or 1 MB per batch.", ["ingestion-api#2"]),
        ),
        score(questions["q01"], make_answer(NO_ANSWER, [])),
        score(questions["q20"], make_answer(NO_ANSWER, [])),
    ]
    report = summarize(results)
    assert report.facts == 0.5, f"expected facts 0.5, got {report.facts}"
    assert report.citations == 0.5, f"expected citations 0.5, got {report.citations}"
    assert report.false_abstentions == 0.5, (
        f"expected false_abstentions 0.5, got {report.false_abstentions}"
    )
    assert report.abstention == 1.0, f"expected abstention 1.0, got {report.abstention}"
    assert report.failures == ["q01"], (
        f"expected failures ['q01'], got {report.failures}"
    )


@pytest.fixture(scope="module")
def assistant(needs_keys, settings, retriever) -> Assistant:
    """Return an assistant over the test store, with the real models in .env.

    It asks for `needs_keys` first, so the live test is skipped without the keys.
    """
    return Assistant(retriever, LLM(settings), settings.k)


@pytest.mark.live
def test_two_real_gold_questions_are_answered_correctly(settings, assistant):
    """Two real gold questions, end to end, are scored correct.

    q13 must be answered with "8" and a citation from the webhooks or changelog
    page, and q20 (who is the CEO?) must get "I don't know". Gemini used to group
    the citations for q13, which hid its correct answer. The answer is shown on
    failure, so a wrong reply can be read without rerunning.
    """
    questions = {q.id: q for q in load_all_questions(settings.evals_path)}
    for qid in ["q13", "q20"]:
        q = questions[qid]
        result = score(q, assistant.answer(q.question))
        assert result.correct, f"question {qid} failed: {result.answer}"
