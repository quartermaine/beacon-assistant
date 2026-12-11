"""LLM judge: a second LLM call checks that an answer only says what its sources say.

The answer evals check facts and citations with string matching, which cannot see a
claim the model made up. The judge reads the sources the assistant was given and its
answer, and replies "faithful" or "unfaithful" with a one-line reason. With tracing
on, the verdict is also added to the answer's trace in Phoenix, next to the steps
that produced it.

The judge is the same model as the assistant, so it may share its blind spots. It
is a second opinion, not ground truth.
"""

from phoenix.client import Client
from pydantic import BaseModel

from beacon.chunking import Chunk
from beacon.config import Settings
from beacon.llm import LLM
from beacon.prompt import format_source

JUDGE_PROMPT = """You check the answers of a documentation assistant.

You get the sources the assistant was given, the question and its answer. Decide if
every claim in the answer is supported by the sources. Ignore the [id] citations.

Reply in exactly two lines:
faithful or unfaithful
one short sentence saying why"""


class Verdict(BaseModel):
    """The judge's decision on one answer."""

    faithful: bool
    reason: str
    tokens: int = 0  # input + output tokens of the judge call


def judge_messages(question: str, chunks: list[Chunk], answer: str) -> list[dict]:
    """Return the chat messages that ask the judge about one answer."""
    sources = "\n\n".join(format_source(chunk) for chunk in chunks)
    user = f"{sources}\n\nQuestion: {question}\n\nAnswer: {answer}"
    return [
        {"role": "system", "content": JUDGE_PROMPT},
        {"role": "user", "content": user},
    ]


def parse_verdict(text: str) -> Verdict:
    """Read the judge's two-line reply.

    The first line is the label, the rest is the reason. Models sometimes add bold
    (**faithful**) or change the case, so compare loosely. Note that "unfaithful"
    contains "faithful", so check how the line starts, not what it contains.
    """
    lines = text.strip().splitlines()
    label = lines[0].strip("* ").lower() if lines else ""
    faithful = label.startswith("faithful")
    reason = " ".join(lines[1:]).strip() if len(lines) > 1 else ""
    return Verdict(faithful=faithful, reason=reason)


def judge(llm: LLM, question: str, chunks: list[Chunk], answer: str) -> Verdict:
    """Ask the judge whether the answer is supported by the chunks."""
    messages = judge_messages(question, chunks, answer)
    reply = llm.complete(messages, temperature=0)
    verdict = parse_verdict(reply.text)
    verdict.tokens = reply.input_tokens + reply.output_tokens
    return verdict


def annotate(settings: Settings, span_id: str, verdict: Verdict) -> None:
    """Add the verdict to the answer's span in Phoenix, as a "faithfulness" label."""
    Client(base_url=settings.phoenix_url).spans.add_span_annotation(
        span_id=span_id,
        annotation_name="faithfulness",
        annotator_kind="LLM",
        label="faithful" if verdict.faithful else "unfaithful",
        score=1.0 if verdict.faithful else 0.0,
        explanation=verdict.reason,
    )
