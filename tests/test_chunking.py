"""Tests for chunking."""

from beacon.chunking import chunk_markdown


def test_chunk_text_starts_with_its_address():
    text = "# Rate Limits\n\n## Bursts\n\nShort bursts are allowed."

    chunks = chunk_markdown("rate-limits", text)

    assert len(chunks) == 1
    assert chunks[0].heading == "Rate Limits > Bursts"
    assert chunks[0].text == "Rate Limits > Bursts\n\nShort bursts are allowed."


def test_address_goes_back_up_after_a_deep_heading():
    text = (
        "# Rate Limits\n\nIntro.\n\n"
        "## Limits by plan\n\nA table.\n\n"
        "### Bursts\n\nShort bursts.\n\n"
        "## Headers\n\nThree headers."
    )

    chunks = chunk_markdown("rate-limits", text)

    assert chunks[-1].heading == "Rate Limits > Headers"


def test_hash_lines_in_code_blocks_are_not_headings():
    text = "# Install\n\n```bash\n# comment\n```"

    chunks = chunk_markdown("cli", text)

    assert len(chunks) == 1
