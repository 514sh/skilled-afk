# Project: skilled-afk

## Vision
Wrap a fine-tuned small LLM (qwen2.5-coder-1.5B) to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. v0 is single-user (the developer fine-tuning the model); long-term: cheap small-model coverage of CREATE, UPDATE, DELETE.

## Todo Tree

<!-- id: SKELETON-ROOT -->
## Walking Skeleton — end-to-end with mock model <!-- parent_id: null -->
- **status**: in_progress
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The Walking Skeleton exercises every layer of the stack (CLI → mock model → validator → JSONL writer) with the smallest possible feature surface. Without it, no other FR can be verified end-to-end. The harness is the bridge between the fine-tune work and a useful daily tool.
- **created**: 2026-06-06
- **spec**:
  - `pip install -e .` (or `uv tool install -e .`) makes `skilled-afk` available on PATH
  - `skilled-afk create --prompt "ping google"` returns a JSON workflow object on stdout, exits 0
  - The output passes the local validator (no unknown node types, required top-level fields present)
  - `skilled-afk feedback <request_id> --accept` appends a row to `~/.local/share/skilled-afk/feedback.jsonl`
  - No network calls in this path (mock model is local, no n8n POST)
  - The whole sequence completes in <2s on a developer laptop

<!-- id: FR-1-ROOT -->
## POSIX one-liner installer <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The one-liner installer is the primary distribution path — without it, neither the developer (you) nor future users can install the CLI. The Walking Skeleton provides the binary; this FR packages it for one-line install.
- **created**: 2026-06-06
- **spec**:
  - On a clean macOS or Linux box with Python 3.11+ available, the command completes in <60s end-to-end
  - The script detects missing `uv` and installs it before continuing
  - After install, `skilled-afk --help` exits 0 and shows the subcommand list
  - The script is idempotent (running it twice does not break anything)
  - On failure (no Python, no internet), exits non-zero with a clear error message
- **depends on**: FR-0

<!-- id: FR-2-ROOT -->
## CLI surface with subcommands <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The CLI surface is the public API for all other commands; without a stable subcommand interface, no other FR is callable from agents or terminals. The Walking Skeleton provides the binary; this FR defines the surface.
- **created**: 2026-06-06
- **spec**:
  - All five subcommands are listed in `skilled-afk --help`
  - Each subcommand has a `--help` with usage
  - Output to stdout is valid JSON for the data-returning subcommands (`create`, `list`, `get`, `device-info`)
  - `feedback` exits 0 on success, non-zero on validation failure (e.g. unknown `request_id`, missing edited file)
  - All error output goes to stderr as structured JSON: `{"error": "<code>", "message": "<human readable>", "details": {...}}`
- **depends on**: FR-0

<!-- id: FR-3-ROOT -->
## ModelBackend protocol with Mock + LlamaCpp implementations <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The ModelBackend protocol decouples the harness from the model — MockBackend enables v0 development and CI reproducibility; LlamaCppBackend enables v0.1 with the real fine-tuned model. Config-driven selection means swapping backends is a one-line change.
- **created**: 2026-06-06
- **spec**:
  - `ModelBackend` is a Python `Protocol` with a `generate(prompt: str, system_prompt: str) -> WorkflowJSON` method
  - `MockBackend` returns a deterministic, valid workflow for any input (used for tests + v0 dev when the real model isn't ready)
  - `LlamaCppBackend` loads a GGUF model from a configured path / HF repo id, runs `llama-cpp-python`, and returns the model's output
  - The CLI selects the backend via config (`inference.backend: mock | llama-cpp`)
  - Swapping backends requires no CLI code changes — only config
  - The system prompt is injected by the harness, not by the model itself
- **depends on**: FR-0

<!-- id: FR-4-ROOT -->
## `create` subcommand <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The `create` subcommand is the primary user-facing capability: it ties together the model backend, the validator, the optional n8n POST, and the request_id flow. The Walking Skeleton exercises the happy path; this FR hardens all failure modes (validation failure, model failure, n8n error).
- **created**: 2026-06-06
- **spec**:
  - `skilled-afk create --prompt "..."` runs the configured model and prints a JSON workflow object to stdout
  - The output passes the local validator (no unknown node types, required top-level fields: `name`, `nodes`, `connections`, `settings` present)
  - With `--post`, the workflow is POSTed to the configured n8n instance (`POST /api/v1/workflows`); on success, the response's `id` and `versionId` are added to the stdout JSON
  - On validation failure, exits non-zero with structured error JSON on stderr (field-level reasons)
  - On model failure (malformed JSON, timeout), exits non-zero with a structured error
  - Generates a `request_id` (UUID4) and returns it in the stdout JSON, so `feedback` can reference it
  - Latency: mock-backend `create` returns in <1s median; CLI startup (excluding model inference) is <2s
- **depends on**: FR-2, FR-3, FR-9

<!-- id: FR-5-ROOT -->
## `list` and `get` subcommands <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The read-side of the n8n API lets agents and humans browse existing workflows, discover what's already there, and verify that `create` succeeded. Required by the v0 single-user workflow (you, running the CLI) and by future agents.
- **created**: 2026-06-06
- **spec**:
  - `skilled-afk list` returns the first 100 workflows from the configured n8n (uses `GET /api/v1/workflows?limit=100`)
  - `skilled-afk list --cursor <c>` continues from a previous response's `nextCursor`
  - `skilled-afk get <id>` returns the workflow matching the id (uses `GET /api/v1/workflows/{id}`)
  - Auth: reads `X-N8N-API-KEY` from config
  - Output is the raw n8n response (so agents can inspect `nextCursor`, `versionId`, etc.)
  - On HTTP error (401, 404, 5xx), exits non-zero with structured error JSON on stderr
- **depends on**: FR-2, FR-8

<!-- id: FR-6-ROOT -->
## `feedback` subcommand + JSONL writer <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The feedback writer is the source of golden training rows for the next fine-tune round. Without it, every retry is a missed SFT/preference pair. The writer is swappable: v0 writes to a local JSONL, v1 swaps to a central API without CLI changes.
- **created**: 2026-06-06
- **spec**:
  - `skilled-afk feedback <request_id> --accept` appends a row with `user_action: "accepted"`
  - `skilled-afk feedback <request_id> --reject` appends a row with `user_action: "rejected"`
  - `skilled-afk feedback <request_id> --edit <file>` appends a row with `user_action: "edited"` and the edited workflow JSON inlined
  - Row schema: `{timestamp, agent_id, cli_version, n8n_target, command, prompt, model_endpoint, generated_workflow_json, duration_ms, retry_count, success, user_action, edited_workflow_json?}`
  - The CLI does NOT verify that `request_id` was actually generated by a prior `create` (it accepts any UUID-shaped value — agents may construct feedback programmatically)
  - Writer is an interface with two implementations: `LocalJSONLWriter` (default) and `NoOpWriter` (tests)
  - On write error (disk full, permission denied), exits non-zero with a structured error
- **depends on**: FR-2

<!-- id: FR-7-ROOT -->
## Device-aware inference (detect + backend select + HF download) <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. Cross-device portability is essential — the developer might run on macOS, Linux + NVIDIA, or Linux + AMD; the CLI must pick a backend + quantization that runs sensibly on the host. The HF download is what fetches the fine-tuned model on first run.
- **created**: 2026-06-06
- **spec**:
  - `skilled-afk device-info` prints: detected device class (`cpu` / `cuda` / `metal` / `rocm`), chosen backend, chosen quantization, HF repo id + revision
  - First-run model download completes in <5 min on a typical broadband connection (10+ MB/s)
  - Subsequent runs skip the download (cache hit); cold-start CLI overhead is <2s
  - Detection logic produces a sensible default per device class:
    - CPU only: `llama-cpp-python` + Q4_K_M
    - NVIDIA CUDA with ≥8 GB VRAM: `llama-cpp-python` + Q5_K_M or FP16 (depends on VRAM)
    - NVIDIA CUDA with <8 GB VRAM: `llama-cpp-python` + Q4_K_M
    - Apple Silicon: `llama-cpp-python` (Metal build) + Q5_K_M
  - The user can override backend / quantization via config
  - The HF revision is pinned (not `latest`) to make the install reproducible
- **depends on**: FR-3

<!-- id: FR-8-ROOT -->
## JSON config at `~/.config/skilled-afk/config.json` <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. Every other command needs config (n8n URL, API key, model repo id). Centralizing it in a single JSON file is essential for the agent-friendly contract; env var override (`SAFK_CONFIG`) supports CI and ephemeral test environments. The Walking Skeleton establishes the binary; this FR adds the config layer.
- **created**: 2026-06-06
- **spec**:
  - Default path: `~/.config/skilled-afk/config.json`; overridable via `SAFK_CONFIG` env var
  - Required fields: `n8n.base_url`, `n8n.api_key`, `model.repo_id`
  - Optional fields: `model.revision`, `model.quantization`, `inference.backend`, `feedback.writer`
  - Invalid config (missing required, wrong type, malformed JSON) exits non-zero with a structured error
  - On missing config, CLI prints a clear error pointing to a `config.example.json` template (shipped with the package)
- **depends on**: FR-0

<!-- id: FR-9-ROOT -->
## Validator (JSON-Schema for top ~30 (type, typeVersion) pairs) <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The validator is the anti-goal guard: a model that hallucinates node types is worse than no model. The validator is the first line of defense — it must reject generated JSON with unknown types, missing required fields, or malformed `parameters` shapes *before* the workflow reaches n8n. The Walking Skeleton exercises the validator; this FR hardens it with a hand-rolled JSON-Schema set covering the top 30 node pairs.
- **created**: 2026-06-06
- **spec**:
  - The validator maintains a JSON-Schema set covering the top 30 `(type, typeVersion)` pairs by frequency in `~/sync/data.jsonl`
  - The set is generated at build time from the training data (or hand-curated if the data is sparse) and committed to `src/skilled_afk/validator/schemas.py`
  - For known pairs, the validator checks: top-level required fields, `name` non-empty, `type` matches, `typeVersion` matches, `parameters` validates against the per-pair schema
  - For unknown `(type, typeVersion)` pairs, the validator does NOT fail — it falls back to structural checks (top-level required fields only)
  - The validator emits a structured error JSON on failure: `{"error": "validation_failed", "reasons": [{"node": "...", "field": "...", "message": "..."}]}`
  - Coverage is testable: a fixture set of bad workflows is fully rejected; known-good workflows pass
- **depends on**: FR-0

<!-- id: FR-10-ROOT -->
## Eval harness (95/5 hash split, runs val through model + harness) <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The eval harness is the only mechanism that makes the "≥70% import success" Done criterion falsifiable. It partitions 95/5 train/val via SHA-256-of-prompt hash (deterministic, no hardcoded seed), runs the val prompts through the model + harness, and gates CI on the pass rate. Works with `MockBackend` in v0; swaps to the real model in v0.1.
- **created**: 2026-06-06
- **spec**:
  - `pytest -m eval` runs the harness
  - With `SAFK_EVAL_MODEL=mock` (env var), the harness uses `MockBackend` and is reproducible in CI
  - With `SAFK_EVAL_MODEL=llama-cpp` (and a configured model), the harness uses the real model (v0.1+; in v0 this branch is skipped)
  - With `SAFK_EVAL_N8N=mock` (default for CI), the harness uses an in-process mock n8n server (httpx mock or `respx` fixture); with `SAFK_EVAL_N8N=<real-url>`, the harness POSTs to a real n8n
  - The 95/5 partition is computed via `int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big") % 100 >= 95`
  - For each val prompt, the harness: (a) runs the model, (b) checks the validator passes, (c) checks the workflow has the same `type`-set as the gold workflow (structural match — exact equality is too strict for v0)
  - Pass rate is reported at the end; CI fails if pass rate < 70% (configurable via `SAFK_EVAL_THRESHOLD`)
  - The harness can be skipped with `pytest -m "not eval"` or by default if no `SAFK_EVAL_MODEL` is set and the real model is not configured
- **depends on**: FR-4, FR-9

<!-- id: NFR-1-ROOT -->
## Performance benchmarks <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. Performance is a user-experience gate — a 30-second `create` is unusable; <1s is the target. The Walking Skeleton establishes the binary; this NFR puts a wall-clock fence around it.
- **created**: 2026-06-06
- **spec**:
  - Cold install (POSIX one-liner on a clean box with Python 3.11+ available) completes in **<60s**
  - First-run model download + device detection completes in **<5 min** on a 10 MB/s connection
  - Subsequent `skilled-afk create` invocations start in **<2s** (excluding model inference time)
  - Mock-backend `create` returns in **<1s median** end-to-end
  - Measured by `scripts/bench.py` and gates CI on the thresholds above
- **depends on**: FR-0

<!-- id: NFR-2-ROOT -->
## Quality bar (validator + eval gate) <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. The quality bar — validator 100% on in-distribution types, eval harness ≥70% on the val split — is the spec's primary acceptance criterion. Fully covered by FR-9 (validator tests) and FR-10 (eval harness); this NFR makes the bar explicit and tracks it as a single acceptance point.
- **created**: 2026-06-06
- **spec**:
  - Generated workflows pass the local validator **100% of the time** for in-distribution node types (zero hallucinated node types reach n8n in CI)
  - **≥70% of val-split prompts** produce workflows that pass the validator + structural-match check (the eval harness)
  - All unit + integration tests pass; eval harness passes the threshold in CI with `SAFK_EVAL_MODEL=mock`
  - Measured by FR-9 unit tests (validator coverage) and FR-10 `pytest -m eval` (pass rate)
- **depends on**: FR-9, FR-10

<!-- id: NFR-3-ROOT -->
## Privacy (egress restriction) <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. Privacy is non-negotiable: the CLI must not leak workflow data to third-party analytics, telemetry, or any HTTP endpoint other than (a) Hugging Face for model download and (b) the configured n8n. The Walking Skeleton establishes `src/`; this NFR enforces the egress boundary statically.
- **created**: 2026-06-06
- **spec**:
  - Network egress is restricted to (a) Hugging Face model download on first run, (b) the configured n8n REST endpoint
  - No third-party analytics, no telemetry, no other HTTP calls
  - Code review: a `rg` for `httpx.get` / `httpx.post` / `requests.get` / `urllib` shows only the two expected endpoints
  - Runtime: `mitmproxy` or `tcpdump` capture during a `create` invocation shows only the two expected endpoints (manual, documented in `docs/privacy.md`)
- **depends on**: FR-0

<!-- id: NFR-4-ROOT -->
## Maintainability (mypy --strict + ruff) <!-- parent_id: null -->
- **status**: pending
- **why**: Wrap a fine-tuned small LLM to convert natural-language prompts into valid n8n workflow JSON, deploy to a self-hosted n8n instance, and collect feedback rows for the next fine-tune round. Maintainability is the long-term tax: a project without type checks and formatting gates rots fast. The Walking Skeleton establishes `src/`; this NFR enforces the tooling baseline.
- **created**: 2026-06-06
- **spec**:
  - `mypy --strict` passes with zero errors
  - `ruff check` and `ruff format --check` pass
  - All public functions have docstrings
  - Code is fully type-hinted (Python 3.11+ syntax)
  - CI runs `mypy --strict` and `ruff` on every commit; both must pass
- **depends on**: FR-0
