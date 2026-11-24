# Beacon Docs Assistant

Answers support questions from the docs of Beacon, a fictional analytics product, with citations.

Work in progress. See the [design](docs/DESIGN.md) and the [roadmap](docs/ROADMAP.md).

## Development
Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pre-commit install   # checks on commit, tests on push
uv run pytest
uv run ruff check
```
