"""The Chunk type, and Markdown docs -> Chunks."""

from pathlib import Path

from markdown_it import MarkdownIt
from pydantic import BaseModel, ConfigDict, Field


class Chunk(BaseModel):
    """One section of a doc: the unit that is embedded, searched and cited.

    The id is "<doc_id>#<n>", the heading is the path of headings above it (like
    "Rate Limits > Bursts"), and the text starts with that path, so a chunk read on
    its own still says where it comes from. Chunks are immutable.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    doc_id: str = Field(min_length=1)
    heading: str = Field(min_length=1)
    text: str = Field(min_length=1)


class Heading(BaseModel):
    """A Markdown heading: its level (1 for #), its title and its lines in the doc."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    level: int = Field(ge=1, le=6)
    title: str = Field(min_length=1)
    start_line: int
    end_line: int


def load_docs(folder: str | Path) -> dict[str, str]:
    """{doc_id: markdown text} for every .md file in folder."""
    return {
        p.stem: p.read_text(encoding="utf-8") for p in sorted(Path(folder).glob("*.md"))
    }


def find_headings(text: str) -> list[Heading]:
    """Return the headings of a Markdown text, in order.

    A real Markdown parser is used, so a "# comment" line inside a code block is
    not taken for a heading.
    """
    headings = []
    tokens = MarkdownIt().enable("table").parse(text)

    for i, tok in enumerate(tokens):
        if tok.type == "heading_open":
            level = int(tok.tag[1])
            title = tokens[i + 1].content
            start, end = tok.map
            headings.append(
                Heading(level=level, title=title, start_line=start, end_line=end)
            )

    return headings


def chunk_markdown(doc_id: str, text: str) -> list[Chunk]:
    """Split a Markdown doc into one chunk per heading section.

    Each section runs from its heading to the next one. Its heading path keeps the
    parents of the heading, and goes back up after a deeper heading. Sections with
    no text under the heading are skipped, and the ids are numbered without gaps.
    """
    headings = find_headings(text)
    lines = text.splitlines()

    path = []
    chunks = []

    for i, heading in enumerate(headings):
        path = path[: heading.level - 1] + [heading.title]

        if i + 1 < len(headings):
            end = headings[i + 1].start_line
        else:
            end = len(lines)

        body = lines[heading.end_line : end]
        body = "\n".join(body).strip()
        heading_path = " > ".join(path)

        if not body:
            continue

        chunks.append(
            Chunk(
                id=f"{doc_id}#{len(chunks)}",
                doc_id=doc_id,
                heading=heading_path,
                text=heading_path + "\n\n" + body,
            )
        )

    return chunks
