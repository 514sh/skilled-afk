# skilled-afk

A single-binary Python CLI that wraps a fine-tuned small LLM
(`qwen2.5-coder-1.5B`) to convert natural-language prompts into valid
[n8n](https://n8n.io/) workflow JSON, deploys them to a self-hosted n8n
instance, and writes feedback rows to a local dataset for the next
fine-tune round.

v0 ships a `MockBackend`; the real model is dropped in via the
`ModelBackend` protocol in v0.1.

## Quick start

```bash
# Install (editable, for development)
uv sync
uv pip install -e .

# Or install as a tool
uv tool install -e .

# Generate a config template
cp config.example.json ~/.config/skilled-afk/config.json

# Run it
skilled-afk --help
skilled-afk create --prompt "ping google every hour"
skilled-afk feedback <request_id> --accept
```

## Subcommands

- `create` — prompt → model → validate → optional POST to n8n
- `list` — list workflows from n8n
- `get` — fetch a single workflow by id
- `feedback` — append a row to `~/.local/share/skilled-afk/feedback.jsonl`
- `device-info` — print detected device class + chosen backend

## Status

Pre-alpha; see `spec.md` for the functional requirements and
`todos.md` for the implementation plan.
