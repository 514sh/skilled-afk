# Spec: skilled-afk

## Metadata
- created: 2026-06-06
- status: signed
- version: 2026-06-06.1
- signed_by: mark
- signed_at: 2026-06-05T17:57:52Z
- source: `intent.md` (locked 2026-06-06)

## Vision
A single-binary Python CLI that wraps a fine-tuned small LLM (qwen2.5-coder-1.5B) to convert natural-language prompts into valid n8n workflow JSON, deploys them to a self-hosted n8n instance, and writes feedback rows to a local dataset for the next fine-tune round. v0 ships the CREATE-only harness with a `MockBackend`; the real model is dropped in via the `ModelBackend` protocol in v0.1. Long-term: cheap local small-model coverage of CREATE, UPDATE, DELETE. Primary v0 user: the developer fine-tuning the model — the harness is the bridge between their fine-tune work and a useful daily tool.

## Scope

### In Scope
- `create` subcommand: prompt → model → validate → optional POST to n8n
- `list` and `get` subcommands: thin wrappers over the n8n REST API
- `feedback` subcommand: accept / reject / edit-on-disk feedback on a prior `create` request, appends a row to a local JSONL
- `device-info` subcommand: prints detected device class + chosen backend + quantization
- Validator: JSON-Schema set for the top ~30 `(type, typeVersion)` pairs by frequency in `~/sync/data.jsonl`
- Eval harness: 95/5 train/val split via SHA-256-of-prompt hash, runs val prompts through model + harness, reports pass rate, gates CI at ≥70%
- `ModelBackend` protocol with `MockBackend` (v0) and `LlamaCppBackend` (v0.1)
- Device detection: CPU arch, GPU vendor, VRAM, RAM; picks inference backend + quantization
- Hugging Face model download on first run, cached for subsequent runs
- JSON config at `~/.config/skilled-afk/config.json`, validated by `pydantic`
- POSIX one-liner installer: detects `python` / `uv`, installs `uv` if missing, runs `uv tool install`
- JSONL feedback writer (swappable interface; v0 impl = local file at `~/.local/share/skilled-afk/feedback.jsonl`)

### Out of Scope
- `update` subcommand (deferred to v1)
- `delete` subcommand (deferred to v1)
- Real telemetry / dataset backend (central API; v0 = local JSONL only)
- MCP / stdio server mode (subcommand is the testable core; v1 may add an MCP wrapper)
- n8n Cloud target (self-hosted only in v0)
- Multi-user, shared, or synced feedback store
- Web UI, TUI, GUI
- n8n credential management (env var / config file only in v0)
- Auto-retraining pipelines (your problem, not the CLI's)
- Windows installer (deferred to v1)
- Real-model integration in v0 (MockBackend only; real model in v0.1)

## Users & Scenarios
- **Developer fine-tuning the model (v0 primary user)**: runs the CLI to generate training data; uses `create` to draft workflows, `feedback` to mark which drafts are gold, accumulates JSONL for the next fine-tune round
- **AI agent (CLI driver role)**: invokes `create` programmatically from Pi / Claude Code / Hermes, receives the workflow JSON on stdout, calls `feedback` based on downstream validation. Output contract: JSON on stdout, structured error JSON on stderr
- **CLI power user (terminal)**: runs `create --prompt "..."` directly, reviews the output, accepts or rejects

## Functional Requirements

### FR-0: Walking Skeleton — end-to-end with mock model
- **description**: A thin end-to-end slice that runs CLI → mock model → validator → JSONL writer on a fresh install, exercising every layer of the stack with the smallest possible feature surface
- **acceptance**:
  - `pip install -e .` (or `uv tool install -e .`) makes `skilled-afk` available on PATH
  - `skilled-afk create --prompt "ping google"` returns a JSON workflow object on stdout, exits 0
  - The output passes the local validator (no unknown node types, required top-level fields present)
  - `skilled-afk feedback <request_id> --accept` appends a row to `~/.local/share/skilled-afk/feedback.jsonl`
  - No network calls in this path (mock model is local, no n8n POST)
  - The whole sequence completes in <2s on a developer laptop
- **priority**: must
- **depends on**: none

### FR-1: POSIX one-liner installer
- **description**: A `curl | sh` script that installs the CLI on macOS / Linux without manual setup
- **acceptance**:
  - On a clean macOS or Linux box with Python 3.11+ available, the command completes in <60s end-to-end
  - The script detects missing `uv` and installs it before continuing
  - After install, `skilled-afk --help` exits 0 and shows the subcommand list
  - The script is idempotent (running it twice does not break anything)
  - On failure (no Python, no internet), exits non-zero with a clear error message
- **priority**: must
- **depends on**: FR-0

### FR-2: CLI surface with subcommands
- **description**: The CLI binary exposes a stable subcommand surface: `create`, `list`, `get`, `feedback`, `device-info`
- **acceptance**:
  - All five subcommands are listed in `skilled-afk --help`
  - Each subcommand has a `--help` with usage
  - Output to stdout is valid JSON for the data-returning subcommands (`create`, `list`, `get`, `device-info`)
  - `feedback` exits 0 on success, non-zero on validation failure (e.g. unknown `request_id`, missing edited file)
  - All error output goes to stderr as structured JSON: `{"error": "<code>", "message": "<human readable>", "details": {...}}`
- **priority**: must
- **depends on**: FR-0

### FR-3: ModelBackend protocol with Mock + LlamaCpp implementations
- **description**: A pluggable protocol for model inference; v0 ships `MockBackend` (always works), v0.1 adds `LlamaCppBackend` (real model)
- **acceptance**:
  - `ModelBackend` is a Python `Protocol` with a `generate(prompt: str, system_prompt: str) -> WorkflowJSON` method
  - `MockBackend` returns a deterministic, valid workflow for any input (used for tests + v0 dev when the real model isn't ready)
  - `LlamaCppBackend` loads a GGUF model from a configured path / HF repo id, runs `llama-cpp-python`, and returns the model's output
  - The CLI selects the backend via config (`inference.backend: mock | llama-cpp`)
  - Swapping backends requires no CLI code changes — only config
  - The system prompt is injected by the harness, not by the model itself
- **priority**: must
- **depends on**: FR-0

### FR-4: `create` subcommand
- **description**: Given a natural-language prompt, run the configured model, validate the workflow, optionally POST to n8n, return the workflow JSON on stdout
- **acceptance**:
  - `skilled-afk create --prompt "..."` runs the configured model and prints a JSON workflow object to stdout
  - The output passes the local validator (no unknown node types, required top-level fields: `name`, `nodes`, `connections`, `settings` present)
  - With `--post`, the workflow is POSTed to the configured n8n instance (`POST /api/v1/workflows`); on success, the response's `id` and `versionId` are added to the stdout JSON
  - On validation failure, exits non-zero with structured error JSON on stderr (field-level reasons)
  - On model failure (malformed JSON, timeout), exits non-zero with a structured error
  - Generates a `request_id` (UUID4) and returns it in the stdout JSON, so `feedback` can reference it
  - Latency: mock-backend `create` returns in <1s median; CLI startup (excluding model inference) is <2s
- **priority**: must
- **depends on**: FR-2, FR-3, FR-9

### FR-5: `list` and `get` subcommands
- **description**: Thin wrappers over the n8n REST API to list workflows and retrieve one by id
- **acceptance**:
  - `skilled-afk list` returns the first 100 workflows from the configured n8n (uses `GET /api/v1/workflows?limit=100`)
  - `skilled-afk list --cursor <c>` continues from a previous response's `nextCursor`
  - `skilled-afk get <id>` returns the workflow matching the id (uses `GET /api/v1/workflows/{id}`)
  - Auth: reads `X-N8N-API-KEY` from config
  - Output is the raw n8n response (so agents can inspect `nextCursor`, `versionId`, etc.)
  - On HTTP error (401, 404, 5xx), exits non-zero with structured error JSON on stderr
- **priority**: must
- **depends on**: FR-2, FR-8

### FR-6: `feedback` subcommand + JSONL writer
- **description**: Append a feedback row to `~/.local/share/skilled-afk/feedback.jsonl` referencing a prior `create` request
- **acceptance**:
  - `skilled-afk feedback <request_id> --accept` appends a row with `user_action: "accepted"`
  - `skilled-afk feedback <request_id> --reject` appends a row with `user_action: "rejected"`
  - `skilled-afk feedback <request_id> --edit <file>` appends a row with `user_action: "edited"` and the edited workflow JSON inlined
  - Row schema: `{timestamp, agent_id, cli_version, n8n_target, command, prompt, model_endpoint, generated_workflow_json, duration_ms, retry_count, success, user_action, edited_workflow_json?}`
  - The CLI does NOT verify that `request_id` was actually generated by a prior `create` (it accepts any UUID-shaped value — agents may construct feedback programmatically)
  - Writer is an interface with two implementations: `LocalJSONLWriter` (default) and `NoOpWriter` (tests)
  - On write error (disk full, permission denied), exits non-zero with a structured error
- **priority**: must
- **depends on**: FR-2

### FR-7: Device-aware inference (detect + backend select + HF download)
- **description**: On first run, detect the user's device (CPU arch, GPU vendor, VRAM, RAM), pick an inference backend + quantization, and download the configured model from Hugging Face
- **acceptance**:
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
- **priority**: must
- **depends on**: FR-3

### FR-8: JSON config at `~/.config/skilled-afk/config.json`
- **description**: The CLI reads a single JSON config file on every invocation; the file is validated by `pydantic` and a clear error is shown on invalid input
- **acceptance**:
  - Default path: `~/.config/skilled-afk/config.json`; overridable via `SAFK_CONFIG` env var
  - Required fields: `n8n.base_url`, `n8n.api_key`, `model.repo_id`
  - Optional fields: `model.revision`, `model.quantization`, `inference.backend`, `feedback.writer`
  - Invalid config (missing required, wrong type, malformed JSON) exits non-zero with a structured error
  - On missing config, CLI prints a clear error pointing to a `config.example.json` template (shipped with the package)
- **priority**: must
- **depends on**: FR-0

### FR-9: Validator (JSON-Schema for top ~30 (type, typeVersion) pairs)
- **description**: A local validator that rejects generated workflows with hallucinated node types, missing required fields, or malformed `parameters` shapes — *before* the workflow reaches n8n
- **acceptance**:
  - The validator maintains a JSON-Schema set covering the top 30 `(type, typeVersion)` pairs by frequency in `~/sync/data.jsonl`
  - The set is generated at build time from the training data (or hand-curated if the data is sparse) and committed to `src/skilled_afk/validator/schemas.py`
  - For known pairs, the validator checks: top-level required fields, `name` non-empty, `type` matches, `typeVersion` matches, `parameters` validates against the per-pair schema
  - For unknown `(type, typeVersion)` pairs, the validator does NOT fail — it falls back to structural checks (top-level required fields only)
  - The validator emits a structured error JSON on failure: `{"error": "validation_failed", "reasons": [{"node": "...", "field": "...", "message": "..."}]}`
  - Coverage is testable: a fixture set of bad workflows is fully rejected; known-good workflows pass
- **priority**: must
- **depends on**: FR-0

### FR-10: Eval harness (95/5 hash split, runs val through model + harness)
- **description**: A `pytest -m eval` marker that loads `~/sync/data.jsonl`, partitions 95/5 train/val via SHA-256-of-prompt hash, runs val prompts through model + harness, asserts validator passes + structural match against the gold workflow, reports pass rate, and gates CI at ≥70%
- **acceptance**:
  - `pytest -m eval` runs the harness
  - With `SAFK_EVAL_MODEL=mock` (env var), the harness uses `MockBackend` and is reproducible in CI
  - With `SAFK_EVAL_MODEL=llama-cpp` (and a configured model), the harness uses the real model (v0.1+; in v0 this branch is skipped)
  - With `SAFK_EVAL_N8N=mock` (default for CI), the harness uses an in-process mock n8n server (httpx mock or `respx` fixture); with `SAFK_EVAL_N8N=<real-url>`, the harness POSTs to a real n8n
  - The 95/5 partition is computed via `int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big") % 100 >= 95`
  - For each val prompt, the harness: (a) runs the model, (b) checks the validator passes, (c) checks the workflow has the same `type`-set as the gold workflow (structural match — exact equality is too strict for v0)
  - Pass rate is reported at the end; CI fails if pass rate < 70% (configurable via `SAFK_EVAL_THRESHOLD`)
  - The harness can be skipped with `pytest -m "not eval"` or by default if no `SAFK_EVAL_MODEL` is set and the real model is not configured
- **priority**: must
- **depends on**: FR-4, FR-9

## Non-Functional Requirements

### NFR-1: Performance
- **requirement**:
  - Cold install (POSIX one-liner on a clean box with Python 3.11+ available) completes in **<60s**
  - First-run model download + device detection completes in **<5 min** on a 10 MB/s connection
  - Subsequent `skilled-afk create` invocations start in **<2s** (excluding model inference time)
  - Mock-backend `create` returns in **<1s median** end-to-end
- **how measured**: a benchmark script in `scripts/bench.py` that times each operation; reports printed in CI logs; pass/fail gates CI on the thresholds above

### NFR-2: Quality
- **requirement**:
  - Generated workflows pass the local validator **100% of the time** for in-distribution node types (zero hallucinated node types reach n8n in CI)
  - **≥70% of val-split prompts** produce workflows that pass the validator + structural-match check (the eval harness)
  - All unit + integration tests pass; eval harness passes the threshold in CI with `SAFK_EVAL_MODEL=mock`
- **how measured**:
  - Validator coverage: a fixture set of bad workflows is fully rejected (unit test)
  - Eval harness: pass rate reported at the end of `pytest -m eval`; CI fails below threshold

### NFR-3: Privacy
- **requirement**: Network egress is restricted to (a) Hugging Face model download on first run, (b) the configured n8n REST endpoint. No third-party analytics, no telemetry, no other HTTP calls.
- **how measured**:
  - Code review: a grep / `rg` for `httpx.get` / `requests.get` shows only the two expected endpoints
  - Runtime: `mitmproxy` or `tcpdump` capture during a `create` invocation shows only the two expected endpoints (manual, documented in `docs/privacy.md`)

### NFR-4: Maintainability
- **requirement**:
  - `mypy --strict` passes with zero errors
  - `ruff check` and `ruff format --check` pass
  - All public functions have docstrings
  - Code is fully type-hinted (Python 3.11+ syntax)
- **how measured**: CI runs `mypy --strict` and `ruff` on every commit; both must pass

## Constraints
- Python 3.11+
- `uv` for packaging and installation (no `pip` / `conda` in the install path)
- Self-hosted n8n only (v0)
- POSIX only for the installer (Windows deferred to v1)
- Single config file format: JSON
- No third-party telemetry or analytics services
- Inference: `llama-cpp-python` (v0); protocol-pluggable for vLLM / others later

## Assumptions
- User has Python 3.11+ on PATH before running the installer
- User has internet access for the first-run HF model download
- Self-hosted n8n is reachable from the CLI's network
- n8n API key has `workflow:write` and `workflow:read` scopes
- `~/sync/data.jsonl` exists and is in the chat-format described (system / user / assistant turns)
- The training data's system prompt is used as the harness's system prompt (matches the data we observed)
- The top 30 `(type, typeVersion)` pairs for the validator are determinable from the training data
- v0 ships with `MockBackend` only; the real fine-tuned model is a separate workstream and is dropped in via FR-3 (ModelBackend protocol) in v0.1

## Open Questions
- (none — all open questions from `intent.md` are resolved)
