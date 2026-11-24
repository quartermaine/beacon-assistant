---
name: pr
description: Check the branch, fill in the PR template and open a labelled pull request
argument-hint: "[--base <branch>] [--draft]"
effort: medium
when_to_use: "Use when a branch is ready to become a pull request."
disable-model-invocation: true
---

<!--
Adapted from "pr" by Florian Bruniaux, licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/):
https://github.com/FlorianBruniaux/claude-code-ultimate-guide/blob/main/examples/skills/pr/SKILL.md
Changed for Python and simplified. This file keeps that license.
-->

# Create pull request

Arguments: $ARGUMENTS (`--base <branch>`, default `main`; `--draft`). Run from this repository's root.

1. **Check.** Run `git fetch origin`. Stop and explain if the branch is the base branch, has uncommitted changes, has no commits beyond `origin/<base>`, or already has an open PR.
2. **Verify.** Run `uv run ruff check`, `uv run ruff format --check` and `uv run pytest -q`. Stop on failure.
3. **Read** the commits and the diff against `origin/<base>`. Warn if the PR mixes unrelated changes or is too large to review easily.
4. **Draft.** Title: `<type>(<scope>): <description>`, for example `feat(store): add Chroma store`. Body: `.github/pull_request_template.md`, without its comments. Explain what changed and why; do not mention `docs/ROADMAP.md` updates or formatting-only changes. Use only facts from the diff and the commands you ran, and ask for the "why" if it is unclear. Tick only what you verified; the user ticks "I read the whole diff". End with `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.
5. **Confirm.** Show the title, body and labels, and wait for approval.
6. **Create.** Make sure the labels exist, then:
   ```bash
   git push -u origin HEAD
   gh pr create --base <base> --title "<title>" --body-file <temp file> --label <label>   # --draft if asked
   ```
7. **Report** the PR URL.

Never commit, force-push, use `--no-verify` or merge.

## Labels

Use one type label, plus `breaking-change` or `WIP` if they apply. Create a missing one with `gh label create <name> --color <color> --description "<use when>"`.

| Label | | Color | Use when |
|---|---|---|---|
| `feature` | 🟢 | 2DA44E | New functionality |
| `fix` | 🔴 | D73A4A | Bug fix |
| `tech` | 🔵 | 0969DA | Refactoring, tests, CI |
| `docs` | 📘 | 54AEFF | Documentation only |
| `security` | 🟣 | 8250DF | Security fix |
| `breaking-change` | ⚫ | 000000 | Breaking changes |
| `WIP` | 🟡 | FBCA04 | Draft PR |
