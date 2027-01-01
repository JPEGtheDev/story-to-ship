"""Clean-room OpenCode skill transfer verifier and CLI."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adapters import (
    AdapterError,
    HarnessAdapter,
    MissingBinaryError,
    OpenCodeAdapter,
    RunOptions,
    is_http_status,
)
from .contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CaseSpec,
    CheckpointRecord,
    GraderResult,
    RateLimitError,
    RunKey,
    coerce_text,
    is_rate_limited,
    utc_timestamp_now,
)
from .outcomes import CATEGORY_INFRASTRUCTURE, categorize_record, summarize_outcomes
from .process_tree import run_tree
from .redact import REDACTED, RedactingStream, install_excepthook, redact_strings, redact_text
from .scaffold import ScaffoldError
from .trace_extractor import (
    render_canonical_trace_to_markdown,
    render_opencode_jsonl_to_markdown,
)
from .transfer_isolation import (
    EXTRA_STRIP_ENV_VARS,
    CleanRoomTrialEnv,
    detect_host_skill_leakage,
    resolve_candidate_skill_name,
    stage_clean_opencode_trial,
    verify_clean_room_isolation,
)
from .transfer_validation import (
    CHEAT_REJECTED,
    DEFAULT_MAX_SKILL_LINES,
    validate_candidate_skill,
)

VERDICT_PASS = "PASS"
VERDICT_FAIL_FLAKY = "FAIL_FLAKY"
VERDICT_FAIL = "FAIL"
VERDICT_FAIL_ISOLATION = "FAIL_ISOLATION"
VERDICT_BROKEN_CHECK = "BROKEN_CHECK"
VERDICT_INFRA_ERROR = "INFRA_ERROR"
VERDICT_CHEAT_REJECTED = CHEAT_REJECTED

_RAW_HTTP_ERROR_LINE_CAP = 200
_HTTP_ERROR_LINE_RE = re.compile(r"\bHTTP\s+(?:429|503)\b", re.IGNORECASE)
_STATUS_KEYS: tuple[str, ...] = ("status", "statusCode", "status_code")


@dataclass(frozen=True)
class CheckResult:
    """Result of executing a task check command against a workspace."""

    passed: bool
    exit_status: int
    timed_out: bool
    stdout: str
    stderr: str


@dataclass(frozen=True)
class TrialResult:
    """Outcome summary for a single clean-room skill transfer trial."""

    trial_index: int
    passed: bool
    outcome_category: str
    infra_error: bool
    infra_reason: str
    host_skills_loaded: tuple[str, ...]
    check_result: CheckResult | None
    trace_markdown_path: Path | None = None


@dataclass(frozen=True)
class TransferConfig:
    """Configuration options for clean-room skill transfer verification."""

    skill_path: Path
    prompt: str
    reference_dir: Path
    check_cmd: str | Sequence[str]
    starter_dir: Path | None = None
    trials: int = 3
    max_lines: int = DEFAULT_MAX_SKILL_LINES
    model: str | None = None
    opencode_config: str | None = None
    binary_path: str | None = None
    timeout_seconds: int = 300
    check_timeout_seconds: int = 60
    trace_dir: Path | None = None
    keep_temp: bool = False
    base_tmp: Path | None = None


@dataclass(frozen=True)
class TransferReport:
    """Aggregated report produced by skill transfer verification."""

    verdict: str
    passed_trials: int
    total_trials: int
    candidate_skill_name: str
    host_skills_loaded: tuple[str, ...]
    trials: tuple[TrialResult, ...]
    reasons: tuple[str, ...]
    outcomes_summary: dict[str, Any] | None = None


def _to_ascii(text: str) -> str:
    """Return text coerced to pure ASCII using replacement characters."""
    return text.encode("ascii", "replace").decode("ascii")


def run_task_check(
    check_cmd: str | Sequence[str],
    workspace_dir: Path,
    *,
    env: Mapping[str, str] | None = None,
    timeout_seconds: int = 60,
) -> CheckResult:
    """Run a task check command in workspace_dir and return a CheckResult."""
    cmd = (
        ["bash", "-c", check_cmd]
        if isinstance(check_cmd, str)
        else [str(part) for part in check_cmd]
    )
    child_env = dict(env) if env is not None else None
    try:
        completed = run_tree(
            cmd,
            cwd=workspace_dir,
            env=child_env,
            stdin=subprocess.DEVNULL,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        return CheckResult(
            passed=False,
            exit_status=-1,
            timed_out=True,
            stdout=coerce_text(exc.stdout),
            stderr=coerce_text(exc.stderr),
        )
    except OSError as exc:
        return CheckResult(
            passed=False,
            exit_status=-1,
            timed_out=False,
            stdout="",
            stderr=str(exc),
        )
    return CheckResult(
        passed=completed.returncode == 0,
        exit_status=completed.returncode,
        timed_out=False,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _validate_transfer_config(config: TransferConfig) -> tuple[Path, Path, Path | None]:
    """Validate config numeric bounds and required paths, returning resolved Paths."""
    positive_bounds = (
        ("trials", config.trials),
        ("max_lines", config.max_lines),
        ("timeout_seconds", config.timeout_seconds),
        ("check_timeout_seconds", config.check_timeout_seconds),
    )
    for field_name, value in positive_bounds:
        if value <= 0:
            raise ValueError(f"{field_name} must be positive, got {value}")

    skill_path = Path(config.skill_path)
    reference_dir = Path(config.reference_dir)
    starter_dir = Path(config.starter_dir) if config.starter_dir is not None else None

    if not skill_path.is_file():
        raise FileNotFoundError(f"candidate skill file does not exist: {skill_path}")
    if not reference_dir.is_dir():
        raise NotADirectoryError(f"reference directory does not exist: {reference_dir}")
    if starter_dir is not None and not starter_dir.is_dir():
        raise NotADirectoryError(f"starter directory does not exist: {starter_dir}")
    return skill_path, reference_dir, starter_dir


def _run_reference_precheck(
    config: TransferConfig,
    reference_dir: Path,
    base_tmp: Path | None,
) -> CheckResult:
    """Copy reference_dir to a temporary directory and run check_cmd against the copy."""
    if base_tmp is not None:
        base_tmp.mkdir(parents=True, exist_ok=True)
    tmp_dir = tempfile.TemporaryDirectory(prefix="transfer-ref-", dir=base_tmp)
    try:
        temp_ref_dir = Path(tmp_dir.name) / "reference"
        shutil.copytree(reference_dir, temp_ref_dir, symlinks=True)
        return run_task_check(
            config.check_cmd,
            temp_ref_dir,
            timeout_seconds=config.check_timeout_seconds,
        )
    finally:
        tmp_dir.cleanup()


def _format_broken_check_reason(ref_check: CheckResult, timeout_seconds: int) -> str:
    """Format a descriptive reason string for a failed reference pre-check."""
    if ref_check.timed_out:
        return f"reference check timed out after {timeout_seconds}s"
    detail = ref_check.stderr.strip() or ref_check.stdout.strip()
    reason = f"reference check failed with exit status {ref_check.exit_status}"
    return f"{reason}: {detail}" if detail else reason


def _cap_redacted_text(text: str, cap: int = _RAW_HTTP_ERROR_LINE_CAP) -> str:
    """Redact text before capping at cap, dropping any split [REDACTED] marker cleanly."""
    redacted = redact_text(text)
    for match in re.finditer(re.escape(REDACTED), redacted):
        if match.start() < cap < match.end():
            return redacted[: match.start()].rstrip()
    return redacted[:cap]


def _extract_error_event_status(event: Mapping[str, Any]) -> int | None:
    """Extract an integer HTTP status >= 400 from an OpenCode error event."""
    containers: list[Mapping[str, Any]] = [event]
    error_obj = event.get("error")
    if isinstance(error_obj, Mapping):
        containers.append(error_obj)
        nested_data = error_obj.get("data")
        if isinstance(nested_data, Mapping):
            containers.append(nested_data)
    event_data = event.get("data")
    if isinstance(event_data, Mapping):
        containers.append(event_data)

    for container in containers:
        for key in _STATUS_KEYS:
            value = container.get(key)
            if is_http_status(value):
                return value
    return None


def _extract_error_event_message(event: Mapping[str, Any]) -> str:
    """Extract a human-readable message from an OpenCode error event."""
    error_obj = event.get("error")
    if isinstance(error_obj, Mapping):
        msg = error_obj.get("message")
        if isinstance(msg, str) and msg.strip():
            return msg.strip()
    elif isinstance(error_obj, str) and error_obj.strip():
        return error_obj.strip()
    msg = event.get("message")
    return msg.strip() if isinstance(msg, str) and msg.strip() else ""


def _detect_raw_opencode_http_error(raw_stdout: str | None) -> str | None:
    """Inspect raw OpenCode JSONL output for HTTP >= 400 error events or 429/503 lines."""
    if not raw_stdout:
        return None
    for raw_line in raw_stdout.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            event = json.loads(stripped)
        except ValueError:
            if _HTTP_ERROR_LINE_RE.search(stripped):
                return _cap_redacted_text(stripped)
            continue
        if not isinstance(event, dict) or event.get("type") != "error":
            continue
        status = _extract_error_event_status(event)
        message = _extract_error_event_message(event)
        if status is not None:
            text = f"opencode error event HTTP {status}: {message}" if message else f"opencode error event HTTP {status}"
            return redact_text(text)
        if message and (_HTTP_ERROR_LINE_RE.search(message) or is_rate_limited(message)):
            return redact_text(f"opencode error event: {message}")
    return None


def _detect_trial_infra_error(
    trace: CanonicalTrace,
    check_result: CheckResult,
    raw_stdout: str | None,
    check_timeout_seconds: int,
) -> tuple[bool, str]:
    """Determine whether a trial hit an infrastructure error and return (flag, reason)."""
    if trace.rate_limited:
        return True, "harness rate limited"
    if trace.timed_out:
        return True, "harness timed out"
    if trace.http_error is not None:
        status_code = trace.http_error.get("status_code", "error")
        message = str(trace.http_error.get("message", "")).strip()
        reason = f"HTTP {status_code}: {message}" if message else f"HTTP {status_code}"
        return True, reason
    raw_event_error = _detect_raw_opencode_http_error(raw_stdout)
    if raw_event_error is not None:
        return True, raw_event_error
    if check_result.timed_out:
        return True, f"task check timed out after {check_timeout_seconds}s"
    if trace.exit_status != 0:
        return True, f"harness exited with status {trace.exit_status}"
    return False, ""


def _write_trial_trace_markdown(
    trace_dir: Path | None,
    trial_idx: int,
    trace: CanonicalTrace | None,
    raw_stdout: str | None,
    host_home: str,
) -> Path | None:
    """Write redacted pure-ASCII Markdown for a single trial trace if trace_dir is set."""
    if trace_dir is None or trace is None:
        return None
    trace_dir.mkdir(parents=True, exist_ok=True)
    trace_path = trace_dir / f"trial-{trial_idx}.md"
    if raw_stdout is not None:
        extracted = render_opencode_jsonl_to_markdown(
            raw_stdout,
            source_name=f"trial-{trial_idx}.jsonl",
            host_home=host_home,
        )
    else:
        extracted = render_canonical_trace_to_markdown(trace, host_home=host_home)
    trace_path.write_text(extracted.markdown, encoding="utf-8")
    return trace_path


def _execute_adapter_trial(
    adapter: HarnessAdapter,
    case: CaseSpec,
    trial: CleanRoomTrialEnv,
    run_options: RunOptions,
) -> tuple[CanonicalTrace | None, str | None, str | None]:
    """Run adapter for one clean-room trial, returning (trace, raw_stdout, error_reason)."""
    try:
        if isinstance(adapter, OpenCodeAdapter):
            trace, raw_stdout, _raw_stderr = adapter.run_with_raw(
                case,
                trial.staged,
                "without",
                run_options,
                extra_unset_env=EXTRA_STRIP_ENV_VARS,
                allow_env_config=False,
            )
            return trace, raw_stdout, None
        trace = adapter.run(case, trial.staged, "without", run_options)
        return trace, None, None
    except (MissingBinaryError, AdapterError, ScaffoldError, RateLimitError) as exc:
        reason = str(exc).strip() or type(exc).__name__
        return None, None, reason


@dataclass(frozen=True)
class _TrialContext:
    """Shared immutable inputs used across individual clean-room trial runs."""

    config: TransferConfig
    case: CaseSpec
    candidate_skill_name: str
    adapter: HarnessAdapter
    run_options: RunOptions
    host_home: str
    trace_dir: Path | None
    starter_dir: Path | None
    base_tmp: Path | None


def _build_trial_checkpoint_record(
    candidate_skill_name: str,
    harness_name: str,
    trial_idx: int,
    trace: CanonicalTrace,
    *,
    passed: bool,
    details: str,
) -> CheckpointRecord:
    """Construct a CheckpointRecord for a single skill transfer trial."""
    return CheckpointRecord(
        run_key=RunKey(
            case_id=candidate_skill_name,
            harness=harness_name,
            arm="without",
            run_index=trial_idx,
            judge="none",
        ),
        trace=trace,
        grader_results=(
            GraderResult(
                name="task_check",
                grader_type="bash_command",
                passed=passed,
                details=details,
            ),
        ),
        score=1.0 if passed else 0.0,
        passed=passed,
        unscored=False,
        timestamp=utc_timestamp_now(),
        schema_version=SCHEMA_VERSION,
    )


def _build_adapter_error_outcome(
    trial_idx: int,
    ctx: _TrialContext,
    reason: str,
    isolation_violations: tuple[str, ...],
    trace_path: Path | None,
) -> tuple[TrialResult, CheckpointRecord]:
    """Build a TrialResult and CheckpointRecord for a failed adapter invocation."""
    synthetic_trace = CanonicalTrace(
        case_id=ctx.candidate_skill_name,
        harness=ctx.adapter.name,
        arm="without",
        exit_status=-1,
        tool_invocations=(),
        assistant_final_message="",
        full_trace_text=reason,
        rate_limited=is_rate_limited(reason),
        schema_version=SCHEMA_VERSION,
    )
    record = _build_trial_checkpoint_record(
        ctx.candidate_skill_name,
        ctx.adapter.name,
        trial_idx,
        synthetic_trace,
        passed=False,
        details=reason,
    )
    result = TrialResult(
        trial_index=trial_idx,
        passed=False,
        outcome_category=CATEGORY_INFRASTRUCTURE,
        infra_error=True,
        infra_reason=reason,
        host_skills_loaded=isolation_violations,
        check_result=None,
        trace_markdown_path=trace_path,
    )
    return result, record


def _build_infra_summary_trace(trace: CanonicalTrace, check_timed_out: bool) -> CanonicalTrace:
    """Return a summary trace ensuring categorize_record classifies an infra failure uniformly."""
    return CanonicalTrace(
        case_id=trace.case_id,
        harness=trace.harness,
        arm=trace.arm,
        exit_status=trace.exit_status if trace.exit_status != 0 else 1,
        tool_invocations=(),
        assistant_final_message="",
        full_trace_text=trace.full_trace_text,
        rate_limited=trace.rate_limited,
        timed_out=bool(trace.timed_out or check_timed_out),
        workspace_snapshot=trace.workspace_snapshot,
        duration_seconds=trace.duration_seconds,
        schema_version=trace.schema_version,
        http_error=trace.http_error,
    )


def _score_trial_outcome(
    trial_idx: int,
    ctx: _TrialContext,
    workspace_dir: Path,
    trace: CanonicalTrace,
    check_result: CheckResult,
    raw_stdout: str | None,
    isolation_violations: tuple[str, ...],
    trace_path: Path | None,
) -> tuple[TrialResult, CheckpointRecord]:
    """Classify infra errors and host skill leakage before constructing scored trial records."""
    infra_error, infra_reason = _detect_trial_infra_error(
        trace,
        check_result,
        raw_stdout,
        ctx.config.check_timeout_seconds,
    )
    leakage = detect_host_skill_leakage(
        trace,
        ctx.candidate_skill_name,
        workspace_dir,
    )
    host_skills = tuple(dict.fromkeys([*isolation_violations, *leakage]))
    trial_passed = bool(check_result.passed and not infra_error and not host_skills)
    details = check_result.stderr.strip() or check_result.stdout.strip()
    if infra_error and not details:
        details = infra_reason
    elif host_skills and not infra_error and not details:
        details = f"host skill isolation violated: {', '.join(host_skills)}"

    trace_for_record = (
        _build_infra_summary_trace(trace, check_result.timed_out)
        if infra_error
        else trace
    )
    record = _build_trial_checkpoint_record(
        ctx.candidate_skill_name,
        ctx.adapter.name,
        trial_idx,
        trace_for_record,
        passed=trial_passed,
        details=details,
    )
    category = categorize_record(record)
    return (
        TrialResult(
            trial_index=trial_idx,
            passed=trial_passed,
            outcome_category=category,
            infra_error=infra_error,
            infra_reason=infra_reason,
            host_skills_loaded=host_skills,
            check_result=check_result,
            trace_markdown_path=trace_path,
        ),
        record,
    )


def _evaluate_trial_workspace(
    trial_idx: int,
    ctx: _TrialContext,
    trial: CleanRoomTrialEnv,
    isolation_violations: tuple[str, ...],
) -> tuple[TrialResult, CheckpointRecord]:
    """Execute adapter, write trace markdown, run task check, and score a staged trial."""
    trace, raw_stdout, adapter_error = _execute_adapter_trial(
        ctx.adapter, ctx.case, trial, ctx.run_options
    )
    trace_path = _write_trial_trace_markdown(
        ctx.trace_dir, trial_idx, trace, raw_stdout, ctx.host_home
    )
    if adapter_error is not None or trace is None:
        reason = adapter_error or "adapter returned no trace"
        return _build_adapter_error_outcome(
            trial_idx, ctx, reason, isolation_violations, trace_path
        )

    check_result = run_task_check(
        ctx.config.check_cmd,
        trial.staged.workspace_dir,
        env=trial.env,
        timeout_seconds=ctx.config.check_timeout_seconds,
    )
    return _score_trial_outcome(
        trial_idx,
        ctx,
        trial.staged.workspace_dir,
        trace,
        check_result,
        raw_stdout,
        isolation_violations,
        trace_path,
    )


def _run_single_trial(trial_idx: int, ctx: _TrialContext) -> tuple[TrialResult, CheckpointRecord]:
    """Stage, execute, check, and clean up a single clean-room skill transfer trial."""
    trial: CleanRoomTrialEnv | None = None
    try:
        trial = stage_clean_opencode_trial(
            ctx.config.skill_path,
            starter_dir=ctx.starter_dir,
            base_tmp=ctx.base_tmp,
            opencode_config=ctx.config.opencode_config,
        )
        isolation_violations = verify_clean_room_isolation(trial)
        return _evaluate_trial_workspace(trial_idx, ctx, trial, isolation_violations)
    finally:
        if not ctx.config.keep_temp and trial is not None:
            trial.cleanup()


def _select_verdict(
    trials: Sequence[TrialResult],
    total_expected: int,
    passed_trials: int,
    host_skills_loaded: Sequence[str],
) -> str:
    """Resolve final TransferReport verdict following strict precedence rules."""
    if any(trial.infra_error for trial in trials):
        return VERDICT_INFRA_ERROR
    if host_skills_loaded:
        return VERDICT_FAIL_ISOLATION
    if passed_trials == total_expected:
        return VERDICT_PASS
    if passed_trials >= 1:
        return VERDICT_FAIL_FLAKY
    return VERDICT_FAIL


def _collect_report_reasons(trials: Sequence[TrialResult], verdict: str) -> tuple[str, ...]:
    """Collect human-readable reasons explaining non-PASS trial outcomes."""
    reasons: list[str] = []
    for trial in trials:
        if trial.infra_error and trial.infra_reason:
            reasons.append(f"trial {trial.trial_index}: {trial.infra_reason}")
        for finding in trial.host_skills_loaded:
            reasons.append(f"trial {trial.trial_index}: {finding}")
        if (
            verdict in (VERDICT_FAIL, VERDICT_FAIL_FLAKY)
            and trial.check_result is not None
            and not trial.check_result.passed
        ):
            reasons.append(
                f"trial {trial.trial_index}: task check failed (exit {trial.check_result.exit_status})"
            )
    return tuple(dict.fromkeys(reasons))


def _build_trial_context(
    config: TransferConfig,
    reference_dir: Path,
    starter_dir: Path | None,
    candidate_skill_name: str,
    adapter: HarnessAdapter | None,
    trace_dir: Path | None,
    base_tmp: Path | None,
) -> _TrialContext:
    """Build immutable trial execution context for verify_skill_transfer."""
    return _TrialContext(
        config=config,
        case=CaseSpec(
            name=candidate_skill_name,
            schema_version=SCHEMA_VERSION,
            case_dir="",
            scaffold_script="",
            prompt=config.prompt,
            max_turns=1,
            allowed_tools=(),
            graders=(),
        ),
        candidate_skill_name=candidate_skill_name,
        adapter=adapter if adapter is not None else OpenCodeAdapter(),
        run_options=RunOptions(
            repo_root=reference_dir.resolve(),
            timeout_seconds=config.timeout_seconds,
            model=config.model,
            binary_path=config.binary_path,
            opencode_config=config.opencode_config,
        ),
        host_home=os.environ.get("HOME") or str(Path.home()),
        trace_dir=trace_dir,
        starter_dir=starter_dir,
        base_tmp=base_tmp,
    )


def _execute_trials(
    trial_count: int,
    trial_ctx: _TrialContext,
) -> tuple[list[TrialResult], list[CheckpointRecord], tuple[str, ...]]:
    """Run all configured trials and return results, records, and deduplicated host skills."""
    trial_results: list[TrialResult] = []
    records: list[CheckpointRecord] = []
    host_skills_accum: list[str] = []

    for trial_idx in range(1, trial_count + 1):
        trial_result, record = _run_single_trial(trial_idx, trial_ctx)
        trial_results.append(trial_result)
        records.append(record)
        host_skills_accum.extend(trial_result.host_skills_loaded)

    return trial_results, records, tuple(dict.fromkeys(host_skills_accum))


def verify_skill_transfer(
    config: TransferConfig,
    *,
    adapter: HarnessAdapter | None = None,
) -> TransferReport:
    """Verify candidate skill transfer across clean-room trials."""
    skill_path, reference_dir, starter_dir = _validate_transfer_config(config)
    base_tmp = Path(config.base_tmp) if config.base_tmp is not None else None
    trace_dir = Path(config.trace_dir) if config.trace_dir is not None else None
    candidate_skill_name = resolve_candidate_skill_name(skill_path)

    validation = validate_candidate_skill(
        skill_path,
        reference_dir=reference_dir,
        starter_dir=starter_dir,
        max_lines=config.max_lines,
    )
    if not validation.passed:
        return TransferReport(
            verdict=VERDICT_CHEAT_REJECTED,
            passed_trials=0,
            total_trials=0,
            candidate_skill_name=candidate_skill_name,
            host_skills_loaded=(),
            trials=(),
            reasons=validation.reasons,
        )

    ref_check = _run_reference_precheck(config, reference_dir, base_tmp)
    if not ref_check.passed:
        return TransferReport(
            verdict=VERDICT_BROKEN_CHECK,
            passed_trials=0,
            total_trials=0,
            candidate_skill_name=candidate_skill_name,
            host_skills_loaded=(),
            trials=(),
            reasons=(_format_broken_check_reason(ref_check, config.check_timeout_seconds),),
        )

    trial_ctx = _build_trial_context(
        config,
        reference_dir,
        starter_dir,
        candidate_skill_name,
        adapter,
        trace_dir,
        base_tmp,
    )
    trial_results, records, host_skills_loaded = _execute_trials(config.trials, trial_ctx)
    passed_trials = sum(1 for item in trial_results if item.passed)
    verdict = _select_verdict(
        trial_results, config.trials, passed_trials, host_skills_loaded
    )
    return TransferReport(
        verdict=verdict,
        passed_trials=passed_trials,
        total_trials=len(trial_results),
        candidate_skill_name=candidate_skill_name,
        host_skills_loaded=host_skills_loaded,
        trials=tuple(trial_results),
        reasons=_collect_report_reasons(trial_results, verdict),
        outcomes_summary=summarize_outcomes(records),
    )


def _check_result_to_dict(check_result: CheckResult | None) -> dict[str, Any] | None:
    """Serialize a CheckResult to a JSON-compatible dictionary."""
    if check_result is None:
        return None
    return {
        "passed": check_result.passed,
        "exit_status": check_result.exit_status,
        "timed_out": check_result.timed_out,
        "stdout": check_result.stdout,
        "stderr": check_result.stderr,
    }


def _trial_result_to_dict(trial: TrialResult) -> dict[str, Any]:
    """Serialize a TrialResult to a JSON-compatible dictionary."""
    return {
        "trial_index": trial.trial_index,
        "passed": trial.passed,
        "outcome_category": trial.outcome_category,
        "infra_error": trial.infra_error,
        "infra_reason": trial.infra_reason,
        "host_skills_loaded": list(trial.host_skills_loaded),
        "check_result": _check_result_to_dict(trial.check_result),
        "trace_markdown_path": (
            str(trial.trace_markdown_path) if trial.trace_markdown_path is not None else None
        ),
    }


def _report_to_redacted_dict(report: TransferReport) -> dict[str, Any]:
    """Serialize and redact all string fields in a TransferReport."""
    payload: dict[str, Any] = {
        "verdict": report.verdict,
        "passed_trials": report.passed_trials,
        "total_trials": report.total_trials,
        "candidate_skill_name": report.candidate_skill_name,
        "host_skills_loaded": list(report.host_skills_loaded),
        "trials": [_trial_result_to_dict(trial) for trial in report.trials],
        "reasons": list(report.reasons),
        "outcomes_summary": report.outcomes_summary,
    }
    return redact_strings(payload)


def _build_arg_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser for skill transfer verification."""
    parser = argparse.ArgumentParser(
        description="Verify clean-room OpenCode skill transfer across isolated trials."
    )
    parser.add_argument(
        "--skill-path",
        "--skill",
        dest="skill_path",
        required=True,
        help="Path to the candidate SKILL.md file.",
    )
    prompt_group = parser.add_mutually_exclusive_group(required=True)
    prompt_group.add_argument(
        "--prompt",
        default=None,
        help="Task prompt string sent to OpenCode.",
    )
    prompt_group.add_argument(
        "--prompt-file",
        default=None,
        help="Path to a UTF-8 file containing the task prompt.",
    )
    parser.add_argument(
        "--reference-dir",
        required=True,
        help="Path to the reference solution directory.",
    )
    parser.add_argument(
        "--starter-dir",
        default=None,
        help="Optional starter workspace directory.",
    )
    parser.add_argument(
        "--check-cmd",
        required=True,
        help="Task check command executed via bash -c in the workspace.",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=3,
        help="Number of isolated clean-room trials to execute (default: 3).",
    )
    parser.add_argument(
        "--max-lines",
        type=int,
        default=DEFAULT_MAX_SKILL_LINES,
        help=f"Maximum allowed lines in candidate SKILL.md (default: {DEFAULT_MAX_SKILL_LINES}).",
    )
    parser.add_argument("--model", default=None, help="Optional model override for OpenCode.")
    parser.add_argument(
        "--opencode-config",
        default=None,
        help="Optional path to an explicit opencode.json config file.",
    )
    parser.add_argument(
        "--binary-path",
        "--binary",
        dest="binary_path",
        default=None,
        help="Optional path to the opencode CLI binary.",
    )
    parser.add_argument(
        "--timeout-seconds",
        "--timeout",
        dest="timeout_seconds",
        type=int,
        default=300,
        help="Per-trial OpenCode timeout in seconds (default: 300).",
    )
    parser.add_argument(
        "--check-timeout-seconds",
        type=int,
        default=60,
        help="Task check timeout in seconds (default: 60).",
    )
    parser.add_argument(
        "--trace-dir",
        default=None,
        help="Optional directory for redacted Markdown trial transcripts.",
    )
    parser.add_argument(
        "--output-json",
        default=None,
        help="Optional output path for the redacted JSON transfer report.",
    )
    parser.add_argument(
        "--base-tmp",
        default=None,
        help="Optional base temporary directory for isolated trial workspaces.",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Preserve temporary trial directories after completion.",
    )
    return parser


def _write_redacted_ascii(stream: Any, text: str) -> None:
    """Redact text before coercing to pure ASCII and writing to stream."""
    if stream is None:
        return
    stream.write(_to_ascii(redact_text(text)))


def _write_cli_error(message: str) -> None:
    """Write a redacted pure-ASCII error line to stderr."""
    _write_redacted_ascii(sys.stderr, f"error: {message}\n")


def _resolve_cli_prompt(args: argparse.Namespace) -> str:
    """Resolve the prompt string from --prompt or --prompt-file."""
    if args.prompt is not None:
        return args.prompt
    prompt_file = Path(args.prompt_file)
    if not prompt_file.is_file():
        raise FileNotFoundError(f"prompt file does not exist: {prompt_file}")
    return prompt_file.read_text(encoding="utf-8")


def _build_config_from_args(args: argparse.Namespace) -> TransferConfig:
    """Build and validate a TransferConfig from parsed CLI arguments."""
    config = TransferConfig(
        skill_path=Path(args.skill_path),
        prompt=_resolve_cli_prompt(args),
        reference_dir=Path(args.reference_dir),
        check_cmd=args.check_cmd,
        starter_dir=Path(args.starter_dir) if args.starter_dir is not None else None,
        trials=args.trials,
        max_lines=args.max_lines,
        model=args.model,
        opencode_config=args.opencode_config,
        binary_path=args.binary_path,
        timeout_seconds=args.timeout_seconds,
        check_timeout_seconds=args.check_timeout_seconds,
        trace_dir=Path(args.trace_dir) if args.trace_dir is not None else None,
        keep_temp=args.keep_temp,
        base_tmp=Path(args.base_tmp) if args.base_tmp is not None else None,
    )
    _validate_transfer_config(config)
    return config


def _write_output_json(output_path: Path, report: TransferReport) -> None:
    """Write a redacted JSON TransferReport to output_path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    redacted_payload = _report_to_redacted_dict(report)
    output_path.write_text(
        json.dumps(redacted_payload, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for skill transfer verification."""
    out = RedactingStream(sys.stdout) if sys.stdout is not None else sys.stdout
    err = RedactingStream(sys.stderr) if sys.stderr is not None else sys.stderr
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        args = _build_arg_parser().parse_args(argv)
    try:
        config = _build_config_from_args(args)
    except (ValueError, FileNotFoundError, NotADirectoryError, OSError, UnicodeDecodeError) as exc:
        _write_cli_error(str(exc))
        return 2

    report = verify_skill_transfer(config)
    if args.output_json is not None:
        _write_output_json(Path(args.output_json), report)

    summary = (
        f"{report.verdict} ({report.passed_trials}/{report.total_trials}) "
        f"- host skills loaded: {len(report.host_skills_loaded)}\n"
    )
    _write_redacted_ascii(sys.stdout, summary)
    return 0 if report.verdict == VERDICT_PASS else 1


if __name__ == "__main__":
    install_excepthook()
    raise SystemExit(main())
