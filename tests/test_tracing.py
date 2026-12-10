"""Tests for tracing, with the spans kept in memory instead of sent to Phoenix.

An in-memory exporter collects every finished span, so a test can check which spans
a question made and what they recorded. No Phoenix server is needed.
"""

import pytest
from openinference.instrumentation.openai import OpenAIInstrumentor
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from beacon.answer import Assistant
from beacon.llm import LLM
from beacon.store import SearchHit
from beacon.tracing import retrieval_attributes


@pytest.fixture(scope="module")
def spans() -> InMemorySpanExporter:
    """Collect the spans of this file's tests in memory, LLM calls included.

    OpenTelemetry allows one global tracer provider per process, so it is set once.
    """
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    OpenAIInstrumentor().instrument(tracer_provider=provider)
    yield exporter
    OpenAIInstrumentor().uninstrument()


def test_the_retrieved_chunks_are_recorded_in_rank_order(chunks):
    """Each retrieved chunk is recorded with its id, text and score, in rank order.

    The keys follow the OpenInference names, numbered from 0 for the best chunk, so
    Phoenix can show the chunks as a ranked list. A trace then tells whether a bad
    answer came from bad retrieval: the chunks the model saw are right there.
    """
    hits = [
        SearchHit(chunk=chunks[0], score=0.9),
        SearchHit(chunk=chunks[1], score=0.4),
    ]

    attributes = retrieval_attributes(hits)

    assert attributes["retrieval.documents.0.document.id"] == chunks[0].id
    assert attributes["retrieval.documents.1.document.id"] == chunks[1].id
    assert attributes["retrieval.documents.0.document.score"] == 0.9
    assert attributes["retrieval.documents.0.document.content"] == chunks[0].text


@pytest.mark.live
def test_a_question_makes_an_answer_span_with_retrieval_and_the_llm_call_inside(
    needs_keys, spans, settings, retriever
):
    """One real question makes one trace: "answer", with "retrieve" and the LLM call.

    Both inner spans must be children of "answer", so Phoenix shows them as steps of
    one question and not as separate traces. The answer span's output must be the
    text the user got, so a trace can be read without the evals file. The model's
    wording changes between runs, so the output is compared with the returned
    answer, not with a fixed sentence.
    """
    spans.clear()

    answer = Assistant(retriever, LLM(settings), settings.k).answer(
        "How do I rotate an API key?"
    )

    by_name = {s.name: s for s in spans.get_finished_spans()}
    assert "answer" in by_name
    assert "retrieve" in by_name
    llm = next(s for name, s in by_name.items() if name.startswith("ChatCompletion"))

    answer_id = by_name["answer"].context.span_id
    assert by_name["retrieve"].parent.span_id == answer_id
    assert llm.parent.span_id == answer_id
    assert by_name["answer"].attributes["output.value"] == answer.text
