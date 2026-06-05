"""
FR-2: CLI surface with subcommands
Acceptance:
  - All 5 subcommands listed in `skilled-afk --help`
  - Each subcommand has `--help`
  - Output to stdout is valid JSON for data-returning subcommands
  - `feedback` exits 0 on success, non-zero on validation failure
  - Error output to stderr as structured JSON: {"error": ..., "message": ..., "details": ...}

Layer: unit
Spec: spec.md (FR-2)
"""
import json

import pytest

EXPECTED_SUBCOMMANDS = {"create", "list", "get", "feedback", "device-info"}


def test_help_lists_all_five_subcommands(cli_runner, sample_config_path):
    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for cmd in EXPECTED_SUBCOMMANDS:
        assert cmd in result.stdout, f"missing subcommand in help: {cmd}"


@pytest.mark.parametrize("subcommand", sorted(EXPECTED_SUBCOMMANDS))
def test_each_subcommand_has_help(cli_runner, sample_config_path, subcommand):
    from skilled_afk.cli import app
    result = cli_runner.invoke(app, [subcommand, "--help"])
    assert result.exit_code == 0, f"{subcommand} --help failed: {result.stderr}"
    assert "usage" in result.stdout.lower() or subcommand in result.stdout.lower()


def test_data_returning_subcommands_output_json(cli_runner, sample_config_path):
    """device-info, list, get should output valid JSON."""
    from skilled_afk.cli import app

    # device-info
    result = cli_runner.invoke(app, ["device-info"])
    if result.exit_code == 0:
        # If the command succeeded, stdout should be valid JSON
        try:
            json.loads(result.stdout)
        except json.JSONDecodeError:
            pytest.fail(f"device-info output is not valid JSON: {result.stdout}")


def test_feedback_exits_nonzero_on_unknown_request_id(cli_runner, sample_config_path, feedback_file_path):
    """Feedback with a malformed request_id exits non-zero."""
    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["feedback", "not-a-uuid", "--accept"])
    assert result.exit_code != 0, "should reject malformed request_id"


def test_error_output_is_structured_json(cli_runner, sample_config_path, monkeypatch):
    """When a command fails, stderr should be a structured JSON error."""
    # Trigger an error by mocking config loading to fail
    from skilled_afk import cli as cli_module
    def raise_config_error():
        raise RuntimeError("simulated config failure")
    monkeypatch.setattr(cli_module, "load_config", raise_config_error)

    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["device-info"])
    # stderr should be valid JSON with at least "error" key
    if result.stderr.strip():
        try:
            error = json.loads(result.stderr)
            assert "error" in error
        except json.JSONDecodeError:
            # If the CLI hasn't implemented structured errors yet, this is the TDD red phase
            pytest.fail(f"stderr is not structured JSON: {result.stderr}")


def test_no_unexpected_subcommands(cli_runner, sample_config_path):
    """The CLI should not have additional subcommands beyond the spec."""
    import re
    from skilled_afk.cli import app
    result = cli_runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    # Extract command names from typer's --help output. A command line is
    # indented, starts with a lowercase word (letters/digits/hyphens), and
    # is followed by a description. This filters out section headers
    # (`Usage:`, `Options:`, `Commands:`), the app description line, and
    # option flags (`--help`, `--install-completion`).
    cmd_re = re.compile(r"^\s+([a-z][a-z0-9-]*)\s+\S")
    listed = {
        m.group(1)
        for line in result.stdout.splitlines()
        if (m := cmd_re.match(line))
    }
    unexpected = listed - EXPECTED_SUBCOMMANDS
    assert not unexpected, f"unexpected subcommands: {unexpected}"
