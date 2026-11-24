# The Beacon CLI

The `beacon` command-line tool lets you send events, tail live traffic, run exports and manage keys from your terminal.

## Install

```bash
# with pipx (recommended)
pipx install beacon-cli

# or with Homebrew
brew install lumen/tap/beacon
```

## Log in

`beacon login` opens your browser and stores a session token in `~/.config/beacon/credentials.toml`. In CI, set the `BEACON_API_KEY` environment variable instead; it takes precedence over the stored login.

## Common commands

```bash
# Stream events as they arrive, with an optional filter
beacon events tail --filter 'event == "signup"'

# Send events from a JSON Lines file (batched automatically)
beacon events send --file events.jsonl

# Run an on-demand export since a date
beacon export run --dest s3://my-bucket/beacon --since 2026-09-01

# Create a key for CI that can only send events
beacon keys create --name ci --scope events:write
```

## Output formats

Every command accepts `--output table` (the default), `--output json` or `--output yaml`.

## Updating

Run `beacon update` to upgrade in place. The CLI checks for new versions once a day and prints a notice when one is available.
