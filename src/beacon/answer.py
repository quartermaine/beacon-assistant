"""Grounded answers: retrieve the sources, ask the LLM, and check its citations.

The model may cite an id it was never given, or answer without citing anything.
Citations to chunks that were not in the prompt are removed, and an answer with no
valid citation left is not grounded, so the assistant says it doesn't know instead.
"""

import re

from pydantic import BaseModel, Field

from beacon.chunking import Chunk
from beacon.config import Settings
from beacon.llm import LLM, LLMResult
from beacon.prompt import NO_ANSWER, build_prompt
from beacon.retriever import Retriever, load_retriever
from beacon.tracing import (
    CHAIN,
    INPUT,
    KIND,
    OUTPUT,
    RETRIEVER,
    TRACER,
    retrieval_attributes,
)

# A citation is a chunk id in square brackets, like [rate-limits#1].
CITATION = re.compile(r"\[([\w-]+#\d+)\]")
# Several ids in one pair of brackets, like [rate-limits#1, alerts#2].
GROUPED_CITATION = re.compile(r"\[([\w-]+#\d+(?:\s*,\s*[\w-]+#\d+)+)\]")


class Answer(BaseModel):
    """The reply to one question, with what it was based on."""

    text: str  # the answer shown to the user, or NO_ANSWER
    citations: list[str]  # the valid chunk ids cited, in order, without repeats
    abstained: bool  # True when the answer is NO_ANSWER
    sources: list[str]  # ids of the chunks given to the model, best first
    raw: LLMResult  # the model's reply before the checks, with tokens and latency
    chunks: list[Chunk] = Field(default_factory=list)  # the chunks given to the model
    span_id: str | None = None  # the "answer" span in Phoenix, when tracing is on


def find_citations(text: str) -> list[str]:
    """Return the chunk ids cited in a text, in order of first appearance."""

    return list(dict.fromkeys(CITATION.findall(text)))


def remove_invalid_citations(text: str, allowed: set[str]) -> str:
    """Remove the citations to chunks that are not in `allowed`; keep the rest."""

    invalid = set(CITATION.findall(text)) - allowed

    for cid in invalid:
        text = text.replace(f" [{cid}]", "").replace(f"[{cid}]", "")
    return text


def is_no_answer(text: str) -> bool:
    """Return True if the model replied that the sources don't answer the question.

    Models sometimes change the case or the final full stop, so compare loosely.
    """

    needle = NO_ANSWER.rstrip(".").lower()
    return needle in text.lower()


def split_grouped_citations(text: str) -> str:
    """Rewrite grouped citations as one per bracket: [a#1, b#2] -> [a#1] [b#2].

    The prompt asks for one id per bracket, but models sometimes group them. Running
    this first lets the other citation checks, which expect [one-id], see every id.
    """
    for group in GROUPED_CITATION.findall(text):
        ids = [id.strip() for id in group.split(",")]
        text = text.replace(f"[{group}]", " ".join(f"[{id}]" for id in ids))
    return text


class Assistant:
    """Answers questions from the Beacon docs, citing the chunks it used."""

    def __init__(self, retriever: Retriever, llm: LLM, k: int = 5):
        """Keep the retriever, the LLM, and how many chunks to give the model."""
        self._retriever = retriever
        self._llm = llm
        self._k = k

    def answer(self, question: str) -> Answer:
        """Return a grounded answer to the question, or NO_ANSWER."""

        with TRACER.start_as_current_span("answer") as span:
            span.set_attribute(KIND, CHAIN)
            span.set_attribute(INPUT, question)
            context = span.get_span_context()
            span_id = format(context.span_id, "016x") if context.is_valid else None

            with TRACER.start_as_current_span("retrieve") as retrieve_span:
                hits = self._retriever.search(question, k=self._k)
                retrieve_span.set_attribute(KIND, RETRIEVER)
                retrieve_span.set_attribute(INPUT, question)
                retrieve_span.set_attributes(retrieval_attributes(hits))

            chunks = [hit.chunk for hit in hits]
            sources = [chunk.id for chunk in chunks]

            messages = build_prompt(question, chunks)
            raw = self._llm.complete(messages, temperature=0)

            text = split_grouped_citations(raw.text)
            text = remove_invalid_citations(text, set(sources)).strip()
            citations = find_citations(text)

            if is_no_answer(raw.text) or not citations:
                span.set_attribute(OUTPUT, NO_ANSWER)
                return Answer(
                    text=NO_ANSWER,
                    citations=[],
                    abstained=True,
                    sources=sources,
                    raw=raw,
                    chunks=chunks,
                    span_id=span_id,
                )
            span.set_attribute(OUTPUT, text)
            return Answer(
                text=text,
                citations=citations,
                abstained=False,
                sources=sources,
                raw=raw,
                chunks=chunks,
                span_id=span_id,
            )


def load_assistant(settings: Settings) -> Assistant:
    """Return an assistant over the Chroma server, with the models in the settings."""
    retriever = load_retriever(settings)
    llm = LLM(settings)
    return Assistant(retriever=retriever, llm=llm, k=settings.k)
