"""Tracing: record each question's steps as spans and send them to Phoenix.

One question makes one trace:

    answer (CHAIN)            the question in, the checked answer out
    ├── retrieve (RETRIEVER)  the chunks found, with their ids and scores
    └── ChatCompletion (LLM)  the prompt, the reply and the tokens (automatic)

The LLM span is made by the OpenInference instrumentor for the openai library.
The other two are made in `Assistant.answer` with `TRACER`. Their attributes follow
the OpenInference conventions, so Phoenix shows them as a question, documents and
an answer, not as raw key-value pairs.

Tracing is off unless BEACON_PHOENIX_URL is set: then `TRACER` makes spans that go
nowhere and cost almost nothing, so tests and CI need no Phoenix server.
"""

from openinference.semconv.trace import (
    DocumentAttributes,
    OpenInferenceSpanKindValues,
    SpanAttributes,
)
from opentelemetry import trace
from phoenix.otel import register

from beacon.config import Settings
from beacon.store import SearchHit

# Spans are made with this tracer. Until setup_tracing runs, it records nothing.
TRACER = trace.get_tracer("beacon")

PROJECT = "beacon"  # the project name the traces are grouped under in Phoenix

# Attribute names, from the OpenInference conventions.
KIND = SpanAttributes.OPENINFERENCE_SPAN_KIND
INPUT = SpanAttributes.INPUT_VALUE
OUTPUT = SpanAttributes.OUTPUT_VALUE
CHAIN = OpenInferenceSpanKindValues.CHAIN.value
RETRIEVER = OpenInferenceSpanKindValues.RETRIEVER.value


def setup_tracing(settings: Settings) -> bool:
    """Send traces to Phoenix if `phoenix_url` is set. Return True if tracing is on.

    `auto_instrument` traces every call made with the openai library, so the LLM
    calls need no code. `batch` sends spans in the background, so tracing does not
    slow down the answers.
    """
    if not settings.phoenix_url:
        return False
    register(
        endpoint=f"{settings.phoenix_url}/v1/traces",
        project_name=PROJECT,
        auto_instrument=True,
        batch=True,
        verbose=False,
    )
    return True


def retrieval_attributes(hits: list[SearchHit]) -> dict[str, str | float]:
    """Return the span attributes that describe the retrieved chunks.

    OpenInference numbers the documents: the first chunk's id goes in
    "retrieval.documents.0.document.id", its text in
    "retrieval.documents.0.document.content", and its score in
    "retrieval.documents.0.document.score". Phoenix shows them as a ranked list.
    """
    prefix = SpanAttributes.RETRIEVAL_DOCUMENTS  # "retrieval.documents"
    attributes = {}
    for i, hit in enumerate(hits):
        doc = f"{prefix}.{i}"
        attributes[f"{doc}.{DocumentAttributes.DOCUMENT_ID}"] = hit.chunk.id
        attributes[f"{doc}.{DocumentAttributes.DOCUMENT_CONTENT}"] = hit.chunk.text
        attributes[f"{doc}.{DocumentAttributes.DOCUMENT_SCORE}"] = hit.score
    return attributes
