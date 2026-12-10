"""Tests for the retrieval evals.

The scoring is tested on small made-up searches, where the right answer can be
counted by hand. The last test runs the real search on all the gold questions, and
fails if its quality drops below the targets in docs/DESIGN.md, so a change that
makes the search worse turns CI red.
"""

from beacon.evals import EvalQuestion, evaluate, load_questions, reciprocal_rank


def question(id: str, relevant: list[str]) -> EvalQuestion:
    """Return a made-up gold question, using its id as the question text."""
    return EvalQuestion(
        id=id, kind="single", question=id, relevant_docs=relevant, facts=[]
    )


def test_the_gold_set_has_19_answerable_questions(settings):
    """Only the 19 answerable gold questions are scored.

    The 3 unanswerable questions and the small talk have no relevant page, so they
    cannot be scored for retrieval and must be left out.
    """

    questions = load_questions(settings.evals_path)

    assert len(questions) == 19
    assert all(q.relevant_docs for q in questions)


def test_reciprocal_rank_rewards_a_relevant_page_near_the_top():
    """A relevant page scores more the higher it is.

    Rank 1 scores 1, rank 2 scores 0.5, and a list without a relevant page scores 0.
    """

    assert reciprocal_rank(["a", "b", "c"], ["a"]) == 1.0
    assert reciprocal_rank(["a", "b", "c"], ["b"]) == 0.5
    assert reciprocal_rank(["a", "b", "c"], ["d"]) == 0.0


def test_evaluate_scores_a_known_search():
    """Scores of a made-up search, counted by hand.

    The search always returns ["a", "b"]. For q1, the relevant page "a" comes first
    (hit and reciprocal rank 1). For q2, the relevant page "z" is never found (miss,
    0). The averages over the two questions are therefore 0.5.
    """

    questions = [question("q1", ["a"]), question("q2", ["z"])]

    def search(text, k):
        """A made-up search that always returns the same two pages."""
        return ["a", "b"]

    report = evaluate("test", search, questions)

    assert report.hit_at_1 == 0.5
    assert report.mrr == 0.5
    assert report.misses == ["q2"]


def test_the_full_search_meets_the_quality_target(retriever, settings):
    """The full search must meet the retrieval targets in docs/DESIGN.md.

    The targets are hit@1 of at least 0.89 and hit@5 of at least 0.95 on the 19
    answerable gold questions. With so few questions, one question is worth about
    0.05: today 18 of 19 have a relevant page first, and 16 of 19 would fail.
    """

    def search(text, k):
        """The real full search, as page ids."""
        return [h.chunk.doc_id for h in retriever.search(text, k)]

    report = evaluate("full", search, load_questions(settings.evals_path))

    assert report.hit_at_1 >= 0.89
    assert report.hit_at_5 >= 0.95
