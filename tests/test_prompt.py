"""Tests for prompt building, with real chunks from the Beacon docs."""

from beacon.prompt import SYSTEM_PROMPT, build_prompt, format_source


def test_a_source_carries_its_id_and_its_whole_text(chunks):
    """The id tag lets the model cite the chunk; the whole text must reach it."""

    chunk = chunks[0]
    result = format_source(chunk)

    assert f'"{chunk.id}"' in result
    assert chunk.text in result


def test_the_system_prompt_is_the_same_for_every_question(chunks):
    """Only the user message changes, so providers can cache the system prompt."""

    first = build_prompt("How do alerts work?", chunks[:2])
    second = build_prompt("What is the rate limit?", chunks[5:9])

    expected = {"role": "system", "content": SYSTEM_PROMPT}
    assert first[0] == expected
    assert second[0] == expected


def test_the_prompt_for_a_real_question_has_the_doc_that_answers_it(retriever):
    """Retrieval feeds the prompt: the section that answers the question is in it.

    The chunks keep the retriever's order (best first), and the question comes last.
    """

    question = "How do I rotate an API key?"
    hits = retriever.search(question, k=5)

    system, user = build_prompt(question, [hit.chunk for hit in hits])

    assert system["role"] == "system"
    assert user["role"] == "user"
    assert "Authentication > Rotating keys" in user["content"]

    positions = [user["content"].index(f'"{hit.chunk.id}"') for hit in hits]
    assert positions == sorted(positions)

    assert user["content"].endswith(f"Question: {question}")
