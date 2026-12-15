"""CLI orchestrator for the portable eval runner."""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import math
import sys
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO

from .adapters import AdapterError, HarnessAdapter, RunOptions, get_adapter
from .cases import CaseLoadError, load_cases
from .checkpoint import CheckpointError, CheckpointStore
from .contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CaseSpec,
    CheckpointRecord,
    GraderResult,
    RateLimitError,
    RunKey,
)
from .graders import evaluate_all
from .judges import JudgeBackend, JudgeError, get_judge
from .report import REPORT_FILENAME, build_aggregate_report, render_comparison_table, write_report
from .scaffold import ScaffoldError, StagedWorkspace, stage_workspace

EXIT_PASS = 0
EXIT_BELOW_THRESHOLD = 1
EXIT_ERROR = 2
EXIT_RATE_LIMITED = 3

_ABLATION_ARMS: dict[str, tuple[str, ...]] = {
    "with-without": ("with", "without"),
    "with": ("with",),
    "without": ("without",),
}
_JUDGE_CHOICES: tuple[str, ...] = ("none", "claude", "agy")


@dataclass(frozen=True)
class _PlannedRun:
    """Single scheduled eval execution unit."""

    run_key: RunKey
    case: CaseSpec
    adapter: HarnessAdapter
    model: str | None


@dataclass(frozen=True)
class _RunOutcome:
    """Result of executing a single planned eval run."""

    record: CheckpointRecord | None
    rate_limited: bool


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the portable eval runner."""
    parser = argparse.ArgumentParser(
        prog="tools.eval_runner",
        description="Run portable multi-harness skill evaluations with checkpointing.",
    )
    parser.add_argument(
        "--eval-dir",
        default="evals",
        help="Directory containing eval case folders (default: evals).",
    )
    parser.add_argument(
        "--case",
        action="append",
        default=[],
        help="Glob pattern matching case names (repeatable or comma-separated).",
    )
    parser.add_argument(
        "--harness",
        action="append",
        required=True,
        help="Target harness name (repeatable or comma-separated).",
    )
    parser.add_argument(
        "--ablation",
        choices=tuple(_ABLATION_ARMS.keys()),
        default="with",
        help="Ablation arms to execute (default: with).",
    )
    parser.add_argument(
        "--judge",
        choices=_JUDGE_CHOICES,
        default="none",
        help="LLM judge backend to use for llm graders (default: none).",
    )
    parser.add_argument(
        "--judge-model",
        default=None,
        help="Optional model override for the LLM judge backend.",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=1,
        help="Number of repeated runs per case/harness/arm (default: 1).",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory for checkpoint.jsonl and aggregate-report.json.",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Discard any existing checkpoint and re-run all planned runs.",
    )
    parser.add_argument(
        "--include-skipped",
        action="store_true",
        help="Execute cases marked with a skip block in case.yaml.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=1,
        help="Maximum concurrent runs to execute (default: 1).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=1.0,
        help="Minimum pass rate in [0.0, 1.0] required to exit 0 (default: 1.0).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Per-run timeout in seconds (default: 300).",
    )
    parser.add_argument(
        "--claude-model",
        default=None,
        help="Optional model override for the claude harness.",
    )
    parser.add_argument(
        "--agy-model",
        default=None,
        help="Optional model override for the agy harness.",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Preserve staged temporary workspaces after runs finish.",
    )
    return parser


def _write_line(stream: TextIO, message: str) -> None:
    """Write a plain-ASCII line to the given output stream."""
    ascii_msg = message.encode("ascii", errors="replace").decode("ascii")
    stream.write(f"{ascii_msg}\n")


def _split_csv_flags(raw_values: Sequence[str] | None) -> list[str]:
    """Expand repeatable and comma-separated CLI flag values into stripped tokens."""
    if not raw_values:
        return []
    tokens: list[str] = []
    for raw in raw_values:
        for part in raw.split(","):
            stripped = part.strip()
            if stripped:
                tokens.append(stripped)
    return tokens


def _parse_cli_args(
    argv: Sequence[str] | None,
    stdout: TextIO,
    stderr: TextIO,
) -> tuple[argparse.Namespace | None, int | None]:
    """Parse CLI arguments while routing argparse output to provided streams."""
    parser = build_parser()
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        code = exc.code
        if code is None or code == 0:
            return None, EXIT_PASS
        return None, EXIT_ERROR
    return args, None


def _validate_numeric_bounds(args: argparse.Namespace) -> str | None:
    """Return an error message if numeric CLI arguments violate bounds, else None."""
    if args.concurrency < 1:
        return f"invalid --concurrency {args.concurrency}: must be >= 1"
    if args.runs < 1:
        return f"invalid --runs {args.runs}: must be >= 1"
    if math.isnan(args.threshold) or not (0.0 <= args.threshold <= 1.0):
        return f"invalid --threshold {args.threshold}: must be between 0.0 and 1.0"
    if args.timeout < 1:
        return f"invalid --timeout {args.timeout}: must be >= 1"
    return None


def _resolve_harnesses(
    raw_harnesses: Sequence[str],
    adapter_resolver: Callable[[str], HarnessAdapter],
) -> dict[str, HarnessAdapter]:
    """Resolve and verify availability for all requested harness names."""
    harness_names = list(dict.fromkeys(_split_csv_flags(raw_harnesses)))
    if not harness_names:
        raise ValueError("at least one non-empty --harness name is required")
    adapters: dict[str, HarnessAdapter] = {}
    for name in harness_names:
        adapter = adapter_resolver(name)
        adapter.check_available()
        adapters[name] = adapter
    return adapters


def _resolve_judge(
    judge_name: str,
    judge_model: str | None,
    judge_resolver: Callable[..., JudgeBackend | None],
) -> JudgeBackend | None:
    """Resolve and verify availability for the requested judge backend."""
    judge = judge_resolver(judge_name, model=judge_model)
    if judge_name == "none":
        return None
    if judge is None:
        raise ValueError(f"judge backend {judge_name!r} resolved to None")
    judge.check_available()
    return judge


def _load_filtered_cases(
    eval_dir: Path,
    raw_case_flags: Sequence[str] | None,
) -> list[CaseSpec]:
    """Load eval cases matching optional glob patterns before skip filtering."""
    patterns: list[str] | None = None
    if raw_case_flags:
        patterns = _split_csv_flags(raw_case_flags)
        if not patterns:
            raise ValueError("--case provided without any non-empty glob pattern")
    cases = load_cases(eval_dir, glob_patterns=patterns)
    if not cases:
        detail = f" matching {patterns}" if patterns else ""
        raise CaseLoadError(f"no eval cases found in {eval_dir}{detail}")
    return cases


def _select_model(harness_name: str, claude_model: str | None, agy_model: str | None) -> str | None:
    """Select the optional model override configured for a harness."""
    if harness_name == "claude":
        return claude_model
    if harness_name == "agy":
        return agy_model
    return None


def _plan_runs(
    active_cases: Sequence[CaseSpec],
    adapters: dict[str, HarnessAdapter],
    arms: Sequence[str],
    runs: int,
    judge_name: str,
    claude_model: str | None,
    agy_model: str | None,
) -> list[_PlannedRun]:
    """Build the ordered list of planned runs for the current invocation."""
    planned: list[_PlannedRun] = []
    for case in active_cases:
        for harness_name, adapter in adapters.items():
            model = _select_model(harness_name, claude_model, agy_model)
            for arm in arms:
                for run_index in range(runs):
                    run_key = RunKey(
                        case_id=case.name,
                        harness=harness_name,
                        arm=arm,
                        run_index=run_index,
                        judge=judge_name,
                    )
                    planned.append(
                        _PlannedRun(
                            run_key=run_key,
                            case=case,
                            adapter=adapter,
                            model=model,
                        )
                    )
    return planned


def _utc_timestamp_now() -> str:
    """Return the current UTC timestamp formatted as ISO-8601 with Z suffix."""
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _build_checkpoint_record(
    run_key: RunKey,
    trace: CanonicalTrace,
    grader_results: tuple[GraderResult, ...],
) -> CheckpointRecord:
    """Score non-skipped grader results and assemble a CheckpointRecord."""
    scored_results = [result for result in grader_results if not result.skipped]
    if not scored_results:
        unscored = True
        score: float | None = None
        passed: bool | None = None
    else:
        unscored = False
        score = sum(1 for result in scored_results if result.passed is True) / len(
            scored_results
        )
        passed = all(result.passed is True for result in scored_results)
    return CheckpointRecord(
        run_key=run_key,
        trace=trace,
        grader_results=grader_results,
        score=score,
        passed=passed,
        unscored=unscored,
        timestamp=_utc_timestamp_now(),
        schema_version=SCHEMA_VERSION,
    )


def _execute_single_run(
    planned: _PlannedRun,
    *,
    resolve_stage: Callable[..., StagedWorkspace],
    repo_root: Path,
    timeout_seconds: int,
    keep_temp: bool,
    judge: JudgeBackend | None,
    store: CheckpointStore,
    stop_event: threading.Event,
) -> _RunOutcome:
    """Stage, execute, grade, and checkpoint one planned run."""
    if stop_event.is_set():
        return _RunOutcome(record=None, rate_limited=False)

    staged = resolve_stage(planned.case, repo_root)
    run_options = RunOptions(
        repo_root=repo_root,
        timeout_seconds=timeout_seconds,
        model=planned.model,
    )
    try:
        try:
            trace = planned.adapter.run(
                planned.case,
                staged,
                planned.run_key.arm,
                run_options,
            )
        except RateLimitError:
            stop_event.set()
            return _RunOutcome(record=None, rate_limited=True)
    finally:
        if not keep_temp:
            staged.cleanup()

    if trace.rate_limited:
        stop_event.set()
        return _RunOutcome(record=None, rate_limited=True)

    if stop_event.is_set() and judge is not None:
        return _RunOutcome(record=None, rate_limited=False)

    try:
        grader_results = evaluate_all(planned.case.graders, trace, judge=judge)
    except RateLimitError:
        stop_event.set()
        return _RunOutcome(record=None, rate_limited=True)

    record = _build_checkpoint_record(planned.run_key, trace, grader_results)
    store.append(record)
    return _RunOutcome(record=record, rate_limited=False)


def _run_sequential(
    pending: Sequence[_PlannedRun],
    *,
    resolve_stage: Callable[..., StagedWorkspace],
    repo_root: Path,
    timeout_seconds: int,
    keep_temp: bool,
    judge: JudgeBackend | None,
    store: CheckpointStore,
    stop_event: threading.Event,
) -> tuple[list[CheckpointRecord], bool]:
    """Execute pending runs sequentially, halting immediately on rate limit."""
    new_records: list[CheckpointRecord] = []
    rate_limited_hit = False
    for planned in pending:
        if stop_event.is_set():
            break
        outcome = _execute_single_run(
            planned,
            resolve_stage=resolve_stage,
            repo_root=repo_root,
            timeout_seconds=timeout_seconds,
            keep_temp=keep_temp,
            judge=judge,
            store=store,
            stop_event=stop_event,
        )
        if outcome.rate_limited:
            rate_limited_hit = True
            break
        if outcome.record is not None:
            new_records.append(outcome.record)
    return new_records, rate_limited_hit


def _run_concurrent(
    pending: Sequence[_PlannedRun],
    *,
    concurrency: int,
    resolve_stage: Callable[..., StagedWorkspace],
    repo_root: Path,
    timeout_seconds: int,
    keep_temp: bool,
    judge: JudgeBackend | None,
    store: CheckpointStore,
    stop_event: threading.Event,
) -> tuple[list[CheckpointRecord], bool]:
    """Execute pending runs using a ThreadPoolExecutor with a shared stop flag."""
    new_records: list[CheckpointRecord] = []
    rate_limited_hit = False
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(
                _execute_single_run,
                planned,
                resolve_stage=resolve_stage,
                repo_root=repo_root,
                timeout_seconds=timeout_seconds,
                keep_temp=keep_temp,
                judge=judge,
                store=store,
                stop_event=stop_event,
            )
            for planned in pending
        ]
        try:
            for future in concurrent.futures.as_completed(futures):
                if future.cancelled():
                    continue
                outcome = future.result()
                if outcome.rate_limited:
                    rate_limited_hit = True
                    for candidate in futures:
                        candidate.cancel()
                elif outcome.record is not None:
                    new_records.append(outcome.record)
        except Exception:
            stop_event.set()
            for candidate in futures:
                candidate.cancel()
            raise
    return new_records, rate_limited_hit


def main(
    argv: Sequence[str] | None = None,
    *,
    adapter_resolver: Callable[[str], HarnessAdapter] | None = None,
    judge_resolver: Callable[..., JudgeBackend | None] | None = None,
    stage_fn: Callable[..., StagedWorkspace] | None = None,
    repo_root: Path | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the portable eval runner CLI and return an exit status code."""
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr

    args, parse_exit = _parse_cli_args(argv, out_stream, err_stream)
    if parse_exit is not None or args is None:
        return parse_exit if parse_exit is not None else EXIT_ERROR

    bounds_error = _validate_numeric_bounds(args)
    if bounds_error is not None:
        _write_line(err_stream, f"Error: {bounds_error}")
        return EXIT_ERROR

    resolved_repo_root = Path(repo_root) if repo_root is not None else Path.cwd()
    raw_eval_dir = Path(args.eval_dir)
    eval_dir = (
        raw_eval_dir if raw_eval_dir.is_absolute() else resolved_repo_root / raw_eval_dir
    )
    output_dir = Path(args.output_dir)

    resolve_adapter = adapter_resolver if adapter_resolver is not None else get_adapter
    resolve_judge = judge_resolver if judge_resolver is not None else get_judge
    resolve_stage = stage_fn if stage_fn is not None else stage_workspace

    try:
        adapters = _resolve_harnesses(args.harness, resolve_adapter)
        judge = _resolve_judge(args.judge, args.judge_model, resolve_judge)
        all_cases = _load_filtered_cases(eval_dir, args.case)
    except (AdapterError, JudgeError, CaseLoadError, ValueError, OSError) as exc:
        _write_line(err_stream, f"Error: {exc}")
        return EXIT_ERROR

    store = CheckpointStore(output_dir)
    try:
        if args.no_resume:
            store.reset()
            completed: dict[RunKey, CheckpointRecord] = {}
        else:
            completed = store.load_completed()
            for warning in store.warnings:
                _write_line(err_stream, f"Warning: {warning}")
    except CheckpointError as exc:
        _write_line(err_stream, f"Error: {exc}")
        return EXIT_ERROR

    skipped_cases = [
        case.name for case in all_cases if not args.include_skipped and case.skip is not None
    ]
    active_cases = [
        case for case in all_cases if args.include_skipped or case.skip is None
    ]
    arms = _ABLATION_ARMS[args.ablation]
    planned_runs = _plan_runs(
        active_cases,
        adapters,
        arms,
        args.runs,
        args.judge,
        args.claude_model,
        args.agy_model,
    )
    pending_runs = [item for item in planned_runs if item.run_key not in completed]

    stop_event = threading.Event()
    rate_limited_hit = False
    if pending_runs:
        try:
            if args.concurrency == 1:
                new_records, rate_limited_hit = _run_sequential(
                    pending_runs,
                    resolve_stage=resolve_stage,
                    repo_root=resolved_repo_root,
                    timeout_seconds=args.timeout,
                    keep_temp=args.keep_temp,
                    judge=judge,
                    store=store,
                    stop_event=stop_event,
                )
            else:
                new_records, rate_limited_hit = _run_concurrent(
                    pending_runs,
                    concurrency=args.concurrency,
                    resolve_stage=resolve_stage,
                    repo_root=resolved_repo_root,
                    timeout_seconds=args.timeout,
                    keep_temp=args.keep_temp,
                    judge=judge,
                    store=store,
                    stop_event=stop_event,
                )
        except (AdapterError, JudgeError, ScaffoldError, CheckpointError, OSError) as exc:
            _write_line(err_stream, f"Error: {exc}")
            return EXIT_ERROR

        for record in new_records:
            completed[record.run_key] = record

    scoped_records = [
        completed[item.run_key]
        for item in planned_runs
        if item.run_key in completed
    ]
    report = build_aggregate_report(
        scoped_records,
        threshold=args.threshold,
        skipped_cases=skipped_cases,
    )
    try:
        write_report(report, output_dir / REPORT_FILENAME)
    except OSError as exc:
        _write_line(err_stream, f"Error: failed to write report: {exc}")
        return EXIT_ERROR

    out_stream.write(render_comparison_table(report))

    if rate_limited_hit:
        return EXIT_RATE_LIMITED
    return EXIT_PASS if report.meets_threshold else EXIT_BELOW_THRESHOLD
