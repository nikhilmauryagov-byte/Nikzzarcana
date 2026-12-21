# Nikzzarcana — MANTRAKAR

MANTRAKAR is an English-only spell compiler built with the
[Mistral Agents SDK](https://docs.mistral.ai/studio/agents/overview). You type an intent in
chat ("silence my rival", "protect my home"); the agent returns a finished spell as one JSON
object — four English lines with AABB rhyme, a ritual frame, and a closing lock. No Hindi,
no Devanagari, no bīja fields.

The agent is in `main.py`. Quality is enforced by deterministic gates in `validator.py`,
called through the `validate_spell` tool: schema, English-only, banned phrases, line-endings
and AABB rhyme. On failure the agent rewrites only the failing lines, at most 4 attempts.

## Test

```bash
uv run pytest
```

## Run locally

Set `MISTRAL_API_KEY` in `.env`, with a key from Studio's
[API keys](https://console.mistral.ai/api-keys) page. `.env` is git-ignored: never commit it.
If you export `MISTRAL_API_KEY` in your shell instead, it takes precedence over `.env`.

```bash
uv run python main.py "protect my home and family from harm"   # one spell
uv run agents chat                                             # chat with the agent
```

## Deploy (Mistral-managed)

The project must be pushed to GitHub, and the GitHub connector must be enabled on your
Mistral account in Studio with the repository readable by the GitHub App. The key's user
needs a workspace role with Workflows access.

```bash
uv run agents deploy    # builds the commit you pushed
uv run agents chat mantrakar
uv run agents logs mantrakar
```
