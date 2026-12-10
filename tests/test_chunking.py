"""Tests for chunking: small Markdown texts where the right chunks are known."""

from beacon.chunking import chunk_markdown


def test_chunk_text_starts_with_its_address():
    """A chunk's text starts with its heading path, so it makes sense on its own.

    The intro heading has no text of its own, so only one chunk is made.
    """
    text = "# Rate Limits\n\n## Bursts\n\nShort bursts are allowed."

    chunks = chunk_markdown("rate-limits", text)

    assert len(chunks) == 1
    assert chunks[0].heading == "Rate Limits > Bursts"
    assert chunks[0].text == "Rate Limits > Bursts\n\nShort bursts are allowed."


def test_address_goes_back_up_after_a_deep_heading():
    """After a ### heading, the next ## heading drops back to its own level.

    "Headers" is under "Rate Limits", not under "Limits by plan > Bursts".
    """
    text = (
        "# Rate Limits\n\nIntro.\n\n"
        "## Limits by plan\n\nA table.\n\n"
        "### Bursts\n\nShort bursts.\n\n"
        "## Headers\n\nThree headers."
    )

    chunks = chunk_markdown("rate-limits", text)

    assert chunks[-1].heading == "Rate Limits > Headers"


def test_hash_lines_in_code_blocks_are_not_headings():
    """A "# comment" line inside a code block is code, not a new section."""
    text = "# Install\n\n```bash\n# comment\n```"

    chunks = chunk_markdown("cli", text)

    assert len(chunks) == 1
