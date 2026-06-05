# Spec Coverage Matrix

**Spec**: `spec.md` (signed 2026-06-06 by mark)
**Generated**: 2026-06-06
**Verdict**: complete

## Functional Requirements

| FR | Description | Unit | Integration | E2E | Status |
|----|-------------|------|-------------|-----|--------|
| FR-0 | Walking Skeleton — end-to-end with mock model | `unit/test_fr0_walking_skeleton.py` | `integration/test_int_fr0_walking_skeleton.py` | — | ✅ covered |
| FR-1 | POSIX one-liner installer | `unit/test_fr1_installer.py` | — | `e2e/test_e2e_fr1_installer.py` (gap: real install) | ⚠️ unit + e2e-static, e2e-real install is a gap |
| FR-2 | CLI surface with subcommands | `unit/test_fr2_cli_surface.py` | — | `e2e/test_fr2_cli_user.py` | ✅ covered |
| FR-3 | ModelBackend protocol | `unit/test_fr3_model_backend.py` | `integration/test_int_fr3_model_backend.py` | — | ✅ covered |
| FR-4 | `create` subcommand | `unit/test_fr4_create.py` | `integration/test_int_fr4_create.py` | — | ✅ covered |
| FR-5 | `list` and `get` subcommands | `unit/test_fr5_list_get.py` | `integration/test_int_fr5_list_get.py` | — | ✅ covered |
| FR-6 | `feedback` subcommand + JSONL writer | `unit/test_fr6_feedback.py` | `integration/test_int_fr6_feedback.py` | — | ✅ covered |
| FR-7 | Device-aware inference | `unit/test_fr7_device_inference.py` | — | `e2e/test_fr7_device_user.py` | ✅ covered |
| FR-8 | JSON config | `unit/test_fr8_config.py` | — | — | ⚠️ unit-only (config is pure logic; no e2e needed) |
| FR-9 | Validator (JSON-Schema) | `unit/test_fr9_validator.py` | `integration/test_int_fr9_validator.py` | — | ✅ covered |
| FR-10 | Eval harness (95/5 hash split) | `unit/test_fr10_eval_harness.py` | `integration/test_int_fr10_eval_harness.py` | — | ✅ covered |

## Non-Functional Requirements

| NFR | Description | Tests | Status |
|-----|-------------|-------|--------|
| NFR-1 | Performance | `unit/test_nfr1_performance.py` (mock create <1s, subsequent <2s) | ⚠️ partial — install + first-run download are e2e gaps |
| NFR-2 | Quality | covered by FR-9 (validator) + FR-10 (eval harness) | ✅ covered |
| NFR-3 | Privacy | `unit/test_nfr3_privacy.py` (grep for unauthorized HTTP egress) | ✅ covered |
| NFR-4 | Maintainability | `unit/test_nfr4_maintainability.py` (mypy --strict, ruff) | ✅ covered |

## Legend

- ✅ covered: all planned test layers present and exercising the FR
- ⚠️ partial / unit-only: only some layers exist; others intentionally not applicable
- ❌ not implemented: no tests for this FR — gap
- —: layer not applicable for this FR type

## Documented Gaps

The following are explicitly **gaps** — they exist because the test would require infrastructure that's not appropriate for the eval suite (clean containers, real network, real hardware). They should be addressed via separate test infrastructure (e.g., a GitHub Actions matrix run, not pytest):

1. **FR-1 e2e: actual install** — running `curl | sh` on a clean box. Tracked as `pytest.mark.skip` in `e2e/test_e2e_fr1_installer.py`. Run via a separate CI job.
2. **NFR-1: install time benchmark** — requires clean box. Tracked as `pytest.mark.skip` in `unit/test_nfr1_performance.py`.
3. **NFR-1: first-run model download time** — requires network. Tracked as `pytest.mark.skip`.
4. **FR-1 / FR-7 e2e: real device** — `device-info` e2e uses the host's actual device. In CI, this will report `cpu` (no GPU in CI). Coverage gap is acceptable; the unit tests cover the heuristics per device class.

## Test Counts (target, post-implementation)

- **Unit tests**: ~70 test functions across 14 files
- **Integration tests**: ~20 test functions across 7 files
- **E2E tests**: ~12 test functions across 3 files
- **Total**: ~100 test functions

All tests are in the TDD red phase: they will fail with `ModuleNotFoundError: No module named 'skilled_afk'` until the orchestrator's subagents implement the package. This is the expected state of the suite when the eval-suite-builder hands off.
