"""Tests for grounded answers: citation checks, and real questions end to end.

The citation helpers are plain text functions, tested without an LLM. The tests
marked `live` ask real questions through the retriever and the real models in .env.
They are skipped when a key is missing, as in CI. Run only the others with:
    uv run pytest tests/test_answer.py -m "not live"
"""

import pytest

from beacon.answer import (
    Assistant,
    find_citations,
    is_no_answer,
    remove_invalid_citations,
    split_grouped_citations,
)
from beacon.llm import LLM
from beacon.prompt import NO_ANSWER


def test_citations_are_found_in_order_without_repeats():
    """Each cited chunk is listed once, in the order the answer first cites it.

    Models often cite the same chunk after several sentences. The answer should list
    it once, so the user sees a clean list of sources and the evals count it once.
    """
    text = (
        "Use keys [authentication#4]. Limits apply [rate-limits#1] [authentication#4]."
    )

    assert find_citations(text) == ["authentication#4", "rate-limits#1"]


def test_citations_to_chunks_that_were_not_given_are_removed():
    """A citation to a chunk the model never saw is removed; a real one stays.

    Models sometimes make up an id that looks right. Showing it would send the user
    to a source that does not back the answer, so only the given ids may remain.
    """
    text = "It is 600 [rate-limits#1] per minute [pricing#9]."

    clean = remove_invalid_citations(text, {"rate-limits#1"})

    assert "[rate-limits#1]" in clean
    assert "pricing#9" not in clean


def test_grouped_citations_are_split_into_one_per_bracket():
    """Several ids in one pair of brackets become one citation each.

    Gemini often writes [ingestion-api#2, rate-limits#5]. Before this fix the
    citation check found nothing there, so 5 correct answers in the evals were
    replaced by "I don't know". After splitting, both ids are found.
    """
    text = "At most 500 events [ingestion-api#2, rate-limits#5]."

    split = split_grouped_citations(text)

    assert split == "At most 500 events [ingestion-api#2] [rate-limits#5]."
    assert find_citations(split) == ["ingestion-api#2", "rate-limits#5"]


def test_the_no_answer_reply_is_recognised_loosely():
    """The "I don't know" reply is recognised even with a small change in form.

    Models may drop the final full stop or change the case. That is still an
    abstention, while a normal answer must never be taken for one.
    """
    assert is_no_answer(NO_ANSWER)
    assert is_no_answer(NO_ANSWER.rstrip(".").lower())
    assert not is_no_answer("The Team plan allows 600 requests per minute.")


@pytest.fixture(scope="module")
def assistant(needs_keys, settings, retriever) -> Assistant:
    """Return an assistant over the test store, with the real models in .env.

    It is created once for this file, so the live tests share the clients. It asks
    for `needs_keys` first, so the tests are skipped, not broken, without the keys.
    """
    return Assistant(retriever, LLM(settings), settings.k)


@pytest.mark.live
@pytest.mark.usefixtures("needs_keys")
def test_an_answerable_question_cites_the_doc_that_answers_it(assistant):
    """A question the docs answer gets an answer that cites the right doc.

    The whole path runs for real: retrieval, the prompt, the LLM and the citation
    check. Every citation must be one of the chunks given to the model, and one
    must come from the authentication doc, which explains how to rotate a key.
    """
    answer = assistant.answer("How do I rotate an API key?")

    assert not answer.abstained
    assert answer.citations
    assert set(answer.citations) <= set(answer.sources)
    assert any(c.startswith("authentication#") for c in answer.citations)


@pytest.mark.live
@pytest.mark.usefixtures("needs_keys")
def test_a_question_the_docs_do_not_answer_gets_no_answer(assistant):
    """A question the docs cannot answer gets "I don't know", not a guess.

    The docs never name the CEO, so any name would be made up. The assistant must
    abstain with the exact NO_ANSWER text and cite nothing.
    """
    answer = assistant.answer("Who is the CEO of Lumen Analytics?")

    assert answer.abstained
    assert answer.text == NO_ANSWER
    assert answer.citations == []
