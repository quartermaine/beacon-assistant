"""Tests for the LLM judge.

Reading the judge's reply is tested on hand-written replies. The live test gives the
real judge one answer the sources support and one they don't.
"""

import pytest

from beacon.judge import judge, parse_verdict
from beacon.llm import LLM


def test_the_verdict_is_read_from_the_first_line():
    """The first line is the label and the rest is the reason.

    Bold and capitals don't matter, and "unfaithful" must not count as "faithful"
    even though it contains the word.
    """
    good = parse_verdict("faithful\nThe sources say 600.")
    bad = parse_verdict("**Unfaithful**\nNo source mentions a CEO.")

    assert good.faithful
    assert good.reason == "The sources say 600."
    assert not bad.faithful


@pytest.mark.live
def test_the_judge_tells_a_supported_answer_from_a_made_up_one(
    needs_keys, settings, chunks
):
    """The real judge accepts an answer the source supports and rejects a made-up one.

    The source says keys are rotated by hand: create, deploy, revoke. The made-up
    answer says they rotate on their own, which no source says.
    """
    source = next(c for c in chunks if c.id == "authentication#4")  # rotating keys
    llm = LLM(settings)
    question = "How do I rotate an API key?"

    supported = judge(
        llm,
        question,
        [source],
        "Create a new key with the same scopes, deploy it, then revoke the old key.",
    )
    made_up = judge(
        llm,
        question,
        [source],
        "Keys rotate automatically every 30 days; you don't need to do anything.",
    )

    assert supported.faithful
    assert not made_up.faithful
