# Intent: skilled-afk

> Package + binary are `skilled-afk` (the repo directory name). No code yet; this is the handoff from intent → spec. All open questions are resolved (see Notes → Resolved decisions log).

## The Problem

"I'm fine-tuning a small model (qwen2.5-coder-1.5B) to do 'natural language → n8n workflow JSON' so I can stop calling frontier models for routine workflow generation. But the model alone is useless without a harness — install path, integration with the n8n REST API, validation of generated JSON, and a feedback loop that produces clean training rows for the next fine-tune round. I want a CLI that wraps the model and can be called from any agent (Pi, Claude Code, Hermes) or from a terminal."

## The User

You — a developer fine-tuning small LLMs for structured-output tasks. v0 is **single-user (you)**. The CLI optimizes for **"generate clean, importable training rows from my own usage"** first; the open-source release is a v1 concern.

## What They Do Today

- Manually call a frontier model inside a coding agent to draft n8n workflow JSON.
- Paste it into the n8n UI; fix connection typos, wrong `typeVersion`s, and hallucinated node types by hand.
- No systematic dataset collection — every retry is a missed SFT/preference pair.

## What We're Building

A Python CLI (uv-installable; one curl one-liner for fresh POSIX devices) that:

1. **Detects the user's device** (CPU arch, GPU vendor, VRAM, RAM) and **picks an inference backend + quantization** so the fine-tuned model runs sensibly on whatever hardware it's installed on. Default: `llama-cpp-python` + Q4_K_M. CUDA available → larger quant or FP16. Apple Silicon → Metal build.
2. **Downloads the model adapter from Hugging Face** on first run.
3. **Exposes a subcommand surface** callable from any agent or terminal:
   - `skilled-afk create --prompt "..."` → runs the local model, validates the JSON, optionally POSTs to a self-hosted n8n, prints the workflow JSON.
   - `skilled-afk list` / `get <id>` → thin wrappers over the n8n REST API (`X-N8N-API-KEY`).
   - `skilled-afk feedback <request-id> --accept | --reject | --edit <file>` → appends a row to a local JSONL.
4. **Validates generated workflows** before they ever reach n8n. A model that hallucinates node types is worse than no model — this is the single non-negotiable quality bar.
5. **Writes feedback rows to a swappable writer** (v0 impl: local JSONL at `~/.local/share/skilled-afk/feedback.jsonl`; v1 swaps to your central API without CLI changes).

Long-term intent: cheap small-model coverage of **CREATE, UPDATE, DELETE**. v0 ships the **CREATE** harness only.

## Why It Matters

Frontier models are slow and expensive for a task this structured. A fine-tuned 1.5B model running locally is essentially free per call — but only if the install + integration + validation + feedback collection are all solved. The harness is the bridge between the fine-tune work and useful daily tool.

## MVP / Walking Skeleton (v0)

A single Python package, `uv tool install` installable, with:

- **CLI binary** `skilled-afk` with the three subcommands above.
- **`ModelBackend` protocol** + two implementations:
  - `LlamaCppBackend` (default; reads HF repo id from config, downloads once, runs locally).
  - `MockBackend` (for tests + for development before your fine-tune is ready).
- **Validator** (must be "very good" per your bar) that rejects generated JSON *before* it reaches n8n: hand-rolled JSON-Schema set for the top ~30 `(type, typeVersion)` pairs, validating both the `type` allowlist *and* the `parameters` shape. Unknown `(type, typeVersion)` pairs fall back to n8n as the authoritative validator (POST and surface the error).
- **Feedback writer** interface; v0 = local JSONL.
- **Config** in a single JSON file at `~/.config/skilled-afk/config.json` (n8n base URL, API key, model repo id, quantization choice override). JSON was chosen for cross-language agent parsability and ecosystem fit.
- **One-liner installer** (POSIX only in v0 per your call): `curl -LsSf https://install.url | sh` — detects `python` / `uv`, installs `uv` if missing, then runs `uv tool install skilled-afk`. Windows installer is deferred to v1.
- **Eval harness** (per your call: keep in v0): reads `~/sync/data.jsonl`, partitions 95/5 train/val via deterministic SHA-256-of-prompt hash, runs val prompts through the model + harness, asserts n8n import succeeds + validator passes, reports pass rate. Works with `MockBackend` in v0; swaps to the real fine-tuned model in v0.1.

## In Scope

- `create` subcommand wrapping the finetuned model
- `list` / `get` subcommands wrapping n8n REST
- `--feedback` flow (accept / reject / edit-on-disk)
- JSONL feedback writer (swappable; v0 = local file)
- Device detection + default inference backend + quantization selection
- Hugging Face model download (with progress + cache)
- One-liner POSIX installer wrapping `uv tool install` (Windows deferred to v1)
- JSON-to-stdout output contract for agent consumption
- Local JSON config at `~/.config/skilled-afk/config.json` (n8n base URL + API key + model repo id + quantization override)
- Validator: hand-rolled JSON-Schema for top ~30 `(type, typeVersion)` pairs, covering `type` allowlist *and* `parameters` shape. Unknown pairs fall back to n8n validation.
- Eval harness: loads `~/sync/data.jsonl`, deterministic 95/5 split, runs val prompts through model + harness, asserts n8n import + validator pass, reports rate. Built with `MockBackend` in v0; real model in v0.1.

## Out of Scope (Anti-Goals)

- `update` subcommand (needs prompt engineering on the agent side; deferred to v1)
- `delete` subcommand (single API call; trivially added later if you want it)
- Real telemetry / dataset backend (local JSONL only in v0; writer interface is ready for swap)
- MCP / stdio server mode (subcommand is the testable core; v1 may add an MCP wrapper)
- n8n Cloud target (self-hosted only in v0 — single config path)
- Multi-user, shared, or synced feedback store
- Web UI, TUI, GUI
- n8n credential management (env var / config file only in v0; do not touch the n8n credentials API)
- Auto-retraining pipelines (your problem, not the CLI's)
- Windows installer (deferred to v1 per your call)

## Done Looks Like

- `curl -LsSf https://install.url | sh` (macOS/Linux) installs the CLI in **<60s** on a clean machine with Python 3.11+ available.
- `skilled-afk create --prompt "..."` returns a workflow JSON that **successfully imports into a self-hosted n8n instance ≥70% of the time** on the held-out 5% val split from `~/sync/data.jsonl`.
- **Zero hallucinated node types reach n8n** — the validator rejects them locally with a clear error.
- `skilled-afk feedback <id> --reject` appends a row matching the agreed schema to the local JSONL.
- `skilled-afk list` returns the first 100 workflows from the configured n8n.
- The eval harness reports a pass rate and the test suite passes in CI with `MockBackend` (real model coverage deferred to v0.1).
- First-run device detection + model download completes in <5 min on a typical broadband connection; subsequent runs start in <2s.
- `skilled-afk device-info` prints the detected device class and chosen backend/quantization for transparency.

## Tech & Constraints

- **Language:** Python 3.11+
- **Package manager:** `uv` (lockfile + `uv tool install`)
- **HTTP:** `httpx` (sync + async)
- **CLI:** `typer` (typed, ergonomic, plays well with `pydantic`)
- **Config + validation:** `pydantic`
- **Inference (v0):** `llama-cpp-python` as default backend; protocol-pluggable for vLLM/other later
- **Lint/format:** `ruff`
- **Types:** full type hints; `mypy --strict` clean
- **Tests:** `pytest`; mock backend + recorded n8n responses; eval harness integrated as a `pytest` mark so it runs in CI with the mock and on demand with the real model
- **Privacy:** network egress is **only** (a) HF model download on first run, (b) configured n8n REST calls. Feedback writer is local-file only in v0. No third-party analytics.

## Risks & Unknowns

- **The fine-tuned model itself is not ready yet.** v0 ships the harness with a `MockBackend` that returns valid workflows. Real model drops in via the `ModelBackend` protocol when the adapter is uploaded to HF. The harness is what we're building; the model is your separate workstream.
- **"Best inference or quantization per device"** is heuristic in v0. v0 ships a conservative default + a `device-info` subcommand for visibility. v1 refines based on real benchmarks once the model exists.
- **Validator schema coverage** — the n8n API does *not* validate that a node `type` exists, nor that `parameters` matches the `type`+`typeVersion` schema. The validator must own that. v0 ships JSON-Schema for the top ~30 `(type, typeVersion)` pairs (must be "very good" per your call); v0.1 expands based on eval misses. Long-term maintenance of the schema set is on you (or the community).
- **The 70% import-success criterion** is measured against the 5% val partition of `~/sync/data.jsonl`. Partition is computed at runtime via `int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big") % 100 >= 95` — deterministic, no hardcoded seed. The eval harness consumes `conversations[user]` as the prompt and `conversations[assistant]` as the gold workflow. (The file also includes a pre-rendered `text` field in ChatML format — that's the *training* side, not for eval.)
- **Prompt-stability assumption** — the 95/5 hash-based partition is stable only as long as the prompt text is stable. If the prompt is reformatted between fine-tuning and eval (e.g. whitespace, casing), the partition shifts and the val set changes. Acceptable for v0; v0.1 may add a fingerprint key if it bites.
- **Updates will require a CLI version bump** as your fine-tune evolves. The model repo id + revision in config should be a pointer, not a hardcoded string, so swapping adapters is one config change.

## Notes

- Anti-goal you named: **a model that hallucinates node types is worse than no model.** Validation is non-negotiable.
- "Treat the LLM as a blackbox" — the harness's value is everything *around* the model: install, integration, validation, feedback. The fine-tune is your problem; the harness is mine.
- Your fine-tuning pipeline is in Python, so reusing tooling matters — this is why I recommended Python + `uv` over a compiled binary for v0.
- The `feedback.jsonl` rows are exactly the data you'll want for SFT (accepted) and preference (rejected vs. edited) tuning later. The schema is chosen with that in mind.
- **Resolved decisions log** (frozen before spec-builder):
  1. **Config file format = JSON** (your call). Rationale at decision time: cross-language agent parsability + ecosystem fit; the config is small enough that TOML's hand-edit ergonomics advantage is marginal.
  2. **Train/val split = 95/5, computed at runtime** via `int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big") % 100 >= 95`. The data file has no `split` field — the harness computes the partition deterministically per prompt. Tradeoff: depends on the prompt text being stable across fine-tuning and eval; documented in Risks.
  3. **Eval harness in v0** (your call). Built with `MockBackend` first, swaps to the real model in v0.1. The harness is the only mechanism that makes the "≥70% import success" Done criterion falsifiable.
- **Data file format observation** — `~/sync/data.jsonl` has both a structured `conversations` array and a pre-rendered `text` field in ChatML format (`<|im_start|>...<|im_end|>`). The eval harness uses `conversations` directly (it needs to construct its own prompt, not consume a pre-rendered string). The `text` field is the *training* side and is irrelevant to eval. The system prompt (`You are an n8n workflow builder... respond with a single valid n8n workflow JSON object and nothing else`) is part of the harness prompt template — without it, the model would emit prose around the JSON.
