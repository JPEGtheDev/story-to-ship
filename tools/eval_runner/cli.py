"""Command-Line Interface (CLI) orchestrator for the portable eval runner."""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import itertools
import math
import os
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from .adapters import (
    AdapterError,
    HarnessAdapter,
    RunOptions,
    get_adapter,
    resolve_opencode_config_path,
)
from .cases import CaseLoadError, load_cases
from .checkpoint import CheckpointError, CheckpointStore
from .contracts import (
    SCHEMA_VERSION,
    AggregateReport,
    CanonicalTrace,
    CaseSpec,
    CheckpointRecord,
    GraderResult,
    RateLimitError,
    RunKey,
    is_trace_error,
    utc_timestamp_now,
)
from .fingerprint import build_fingerprint
from .graders import evaluate_all
from .judges import JudgeBackend, JudgeError, get_judge
from .redact import RedactingStream, redact_text
from .report import REPORT_FILENAME, build_aggregate_report, render_comparison_table, write_report
from .run_state import RunState, open_run_state, split_by_run_cap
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
_JUDGE_CHOICES: tuple[str, ...] = ("none", "claude", "agy", "local")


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
    blocked_run: RunKey | None = None


@dataclass(frozen=True)
class _PreflightResources:
    """Validated adapters, judge backend, cases, and resolved directories."""

    adapters: dict[str, HarnessAdapter]
    judge: JudgeBackend | None
    cases: list[CaseSpec]
    repo_root: Path
    output_dir: Path
    judge_url: str | None = None


@dataclass(frozen=True)
class _ExecutionContext:
    """Shared dependencies and runtime options for executing planned runs."""

    resolve_stage: Callable[..., StagedWorkspace]
    repo_root: Path
    timeout_seconds: int
    keep_temp: bool
    judge: JudgeBackend | None
    store: CheckpointStore
    stop_event: threading.Event
    opencode_config: str | None = None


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
        help=(
            "Large Language Model (LLM) judge backend to use for llm graders: "
            "none, claude, agy, or local (default: none)."
        ),
    )
    parser.add_argument(
        "--judge-url",
        default=None,
        help=(
            "Base Uniform Resource Locator (URL) for the local OpenAI-compatible Hypertext Transfer Protocol (HTTP) judge endpoint when "
            "--judge local is selected (falls back to EVAL_JUDGE_URL)."
        ),
    )
    parser.add_argument(
        "--judge-model",
        default=None,
        help=(
            "Override model name passed to the LLM judge backend "
            '(defaults to "default" when --judge local is selected).'
        ),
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
        "--max-runs",
        type=int,
        default=None,
        help=(
            "Maximum runs; caps finished runs across all resumes of the output folder "
            "and only tightens a saved cap."
        ),
    )
    parser.add_argument(
        "--retry-errors",
        action="store_true",
        help="Re-run errored or timed-out checkpoint entries while preserving clean runs.",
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
        help="Per-run timeout in seconds (default: 300); a resume with another timeout is refused.",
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
        "--opencode-model",
        default=None,
        help="Optional model override for the opencode harness.",
    )
    parser.add_argument(
        "--opencode-config",
        default=None,
        help=(
            "Optional OpenCode config file path copied into staged workspaces "
            "(falls back to EVAL_OPENCODE_CONFIG)."
        ),
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Preserve staged temporary workspaces after runs finish.",
    )
    return parser


def _write_line(stream: TextIO, message: str) -> None:
    """Write a plain-ASCII line to the given output stream."""
    # redact_text must run before the ASCII replacement, or a non-ASCII secret is partly hidden.
    ascii_msg = redact_text(message).encode("ascii", errors="replace").decode("ascii")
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
    if args.max_runs is not None and args.max_runs < 1:
        return f"invalid --max-runs {args.max_runs}: must be >= 1"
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


def _validate_opencode_config_preflight(
    opencode_config: str | None,
    adapters: Mapping[str, HarnessAdapter],
) -> None:
    """Validate explicit or EVAL_OPENCODE_CONFIG file path before running adapters."""
    if opencode_config is not None:
        resolve_opencode_config_path(opencode_config)
    elif "opencode" in adapters:
        resolve_opencode_config_path(None)


def _resolve_judge(
    judge_name: str,
    judge_model: str | None,
    judge_resolver: Callable[..., JudgeBackend | None] | None = None,
    judge_url: str | None = None,
) -> tuple[JudgeBackend | None, str | None]:
    """Resolve and verify availability for the requested judge backend."""
    if judge_url is not None and judge_name != "local":
        raise ValueError("--judge-url is only valid with --judge local")
    if judge_name == "none":
        if judge_resolver is not None:
            judge_resolver(judge_name, model=judge_model)
        return None, None
    resolver = judge_resolver if judge_resolver is not None else get_judge
    if judge_name == "local":
        judge = resolver(judge_name, model=judge_model, base_url=judge_url)
    else:
        judge = resolver(judge_name, model=judge_model)
    if judge is None:
        raise ValueError(f"judge backend {judge_name!r} resolved to None")
    available = judge.check_available()
    resolved_url = (
        (available if isinstance(available, str) else judge_url)
        if judge_name == "local"
        else None
    )
    return judge, resolved_url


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


def _run_preflight(
    args: argparse.Namespace,
    *,
    repo_root: Path | None,
    adapter_resolver: Callable[[str], HarnessAdapter],
    judge_resolver: Callable[..., JudgeBackend | None] | None,
) -> _PreflightResources:
    """Validate CLI bounds, resolve adapters and judge, and load matching cases."""
    bounds_error = _validate_numeric_bounds(args)
    if bounds_error is not None:
        raise ValueError(bounds_error)

    resolved_repo_root = Path(repo_root) if repo_root is not None else Path.cwd()
    raw_eval_dir = Path(args.eval_dir)
    eval_dir = (
        raw_eval_dir if raw_eval_dir.is_absolute() else resolved_repo_root / raw_eval_dir
    )
    adapters = _resolve_harnesses(args.harness, adapter_resolver)
    _validate_opencode_config_preflight(args.opencode_config, adapters)
    judge, resolved_judge_url = _resolve_judge(
        args.judge,
        args.judge_model,
        judge_resolver,
        judge_url=args.judge_url,
    )
    cases = _load_filtered_cases(eval_dir, args.case)
    return _PreflightResources(
        adapters=adapters,
        judge=judge,
        cases=cases,
        repo_root=resolved_repo_root,
        output_dir=Path(args.output_dir),
        judge_url=resolved_judge_url,
    )


def _initialize_checkpoint(
    store: CheckpointStore,
    *,
    no_resume: bool,
    retry_errors: bool = False,
) -> dict[RunKey, CheckpointRecord]:
    """Load prior completed records; a no-resume run starts empty (open_run_state reset them)."""
    if no_resume:
        return {}
    return store.load_completed(retry_errors=retry_errors)


def _harness_models(
    args: argparse.Namespace,
    adapters: Mapping[str, HarnessAdapter],
) -> dict[str, str | None]:
    """Return the model override each resolved harness runs with, or None for its default."""
    model_overrides = {
        "claude": args.claude_model,
        "agy": args.agy_model,
        "opencode": args.opencode_model,
    }
    return {name: model_overrides.get(name) for name in adapters}


def _invocation_fingerprint(
    args: argparse.Namespace,
    resources: _PreflightResources,
) -> dict[str, Any]:
    """Build the configuration fingerprint saved with the run folder for these flags."""
    # Only an opencode harness reads the config file, so only then is its path resolved.
    opencode_config = None
    if "opencode" in resources.adapters:
        opencode_config = resolve_opencode_config_path(args.opencode_config)
    return build_fingerprint(
        repo_root=resources.repo_root,
        cases=resources.cases,
        harness_models=_harness_models(args, resources.adapters),
        judge=args.judge,
        judge_model=args.judge_model,
        timeout_seconds=args.timeout,
        opencode_config=opencode_config,
        env=os.environ,
        judge_url=resources.judge_url,
    )


def _plan_invocation_runs(
    all_cases: Sequence[CaseSpec],
    adapters: dict[str, HarnessAdapter],
    args: argparse.Namespace,
) -> tuple[list[str], list[_PlannedRun]]:
    """Separate skipped cases and build the ordered list of planned runs."""
    skipped_cases = [
        case.name for case in all_cases if not args.include_skipped and case.skip is not None
    ]
    active_cases = [
        case for case in all_cases if args.include_skipped or case.skip is None
    ]
    model_overrides = _harness_models(args, adapters)
    arms = _ABLATION_ARMS[args.ablation]
    planned = [
        _PlannedRun(
            run_key=RunKey(
                case_id=case.name,
                harness=harness_name,
                arm=arm,
                run_index=run_index,
                judge=args.judge,
            ),
            case=case,
            adapter=adapter,
            model=model_overrides.get(harness_name),
        )
        for case, (harness_name, adapter), arm, run_index in itertools.product(
            active_cases, adapters.items(), arms, range(args.runs)
        )
    ]
    return skipped_cases, planned


def _score_grader_results(
    trace: CanonicalTrace,
    grader_results: tuple[GraderResult, ...],
) -> tuple[float | None, bool | None, bool]:
    """Return (score, passed, unscored) for a trace and its grader results."""
    if is_trace_error(trace):
        return 0.0, False, False
    scored_results = [result for result in grader_results if not result.skipped]
    if not scored_results:
        return None, None, True
    score = sum(1 for result in scored_results if result.passed is True) / len(
        scored_results
    )
    passed = all(result.passed is True for result in scored_results)
    return score, passed, False


def _build_checkpoint_record(
    run_key: RunKey,
    trace: CanonicalTrace,
    grader_results: tuple[GraderResult, ...],
) -> CheckpointRecord:
    """Score non-skipped grader results (failing trace errors) into a CheckpointRecord."""
    score, passed, unscored = _score_grader_results(trace, grader_results)
    return CheckpointRecord(
        run_key=run_key,
        trace=trace,
        grader_results=grader_results,
        score=score,
        passed=passed,
        unscored=unscored,
        timestamp=utc_timestamp_now(),
        schema_version=SCHEMA_VERSION,
    )


def _halt_on_rate_limit(stop_event: threading.Event, run_key: RunKey) -> _RunOutcome:
    """Signal sibling workers to stop and return a rate-limited outcome for the run."""
    stop_event.set()
    return _RunOutcome(record=None, rate_limited=True, blocked_run=run_key)


def _run_adapter_in_staged_workspace(
    planned: _PlannedRun,
    context: _ExecutionContext,
) -> CanonicalTrace:
    """Stage a workspace, invoke the adapter, and clean up unless kept."""
    staged = context.resolve_stage(planned.case, context.repo_root)
    run_options = RunOptions(
        repo_root=context.repo_root,
        timeout_seconds=context.timeout_seconds,
        model=planned.model,
        opencode_config=context.opencode_config,
    )
    try:
        return planned.adapter.run(
            planned.case,
            staged,
            planned.run_key.arm,
            run_options,
        )
    finally:
        if not context.keep_temp:
            staged.cleanup()


def _execute_single_run(
    planned: _PlannedRun,
    context: _ExecutionContext,
) -> _RunOutcome:
    """Stage, execute, grade, and checkpoint one planned run."""
    if context.stop_event.is_set():
        return _RunOutcome(record=None, rate_limited=False)

    context.store.append_started(planned.run_key)
    try:
        trace = _run_adapter_in_staged_workspace(planned, context)
    except RateLimitError:
        return _halt_on_rate_limit(context.stop_event, planned.run_key)

    if trace.rate_limited:
        return _halt_on_rate_limit(context.stop_event, planned.run_key)

    if context.stop_event.is_set() and context.judge is not None:
        return _RunOutcome(record=None, rate_limited=False)

    try:
        grader_results = evaluate_all(planned.case.graders, trace, judge=context.judge)
    except RateLimitError:
        return _halt_on_rate_limit(context.stop_event, planned.run_key)

    record = _build_checkpoint_record(planned.run_key, trace, grader_results)
    context.store.append(record)
    return _RunOutcome(record=record, rate_limited=False)


def _run_sequential(
    pending: Sequence[_PlannedRun],
    context: _ExecutionContext,
) -> tuple[list[CheckpointRecord], list[RunKey]]:
    """Execute pending runs sequentially, halting immediately on rate limit."""
    new_records: list[CheckpointRecord] = []
    for planned in pending:
        if context.stop_event.is_set():
            break
        outcome = _execute_single_run(planned, context)
        if outcome.rate_limited:
            return new_records, _blocked_runs_of([outcome])
        if outcome.record is not None:
            new_records.append(outcome.record)
    return new_records, []


def _blocked_runs_of(outcomes: Sequence[_RunOutcome]) -> list[RunKey]:
    """Return the run keys of the rate-limited outcomes, in order."""
    return [outcome.blocked_run for outcome in outcomes if outcome.blocked_run is not None]


def _cancel_futures(futures: Sequence[concurrent.futures.Future[_RunOutcome]]) -> None:
    """Attempt to cancel any futures that have not yet started."""
    for candidate in futures:
        candidate.cancel()


def _collect_concurrent_outcomes(
    futures: Sequence[concurrent.futures.Future[_RunOutcome]],
    stop_event: threading.Event,
) -> tuple[list[CheckpointRecord], list[RunKey]]:
    """Collect completed future outcomes, cancelling remaining work on rate limit or error.

    Every in-flight run that was rate limited is returned, so each one is listed.
    """
    new_records: list[CheckpointRecord] = []
    blocked_runs: list[RunKey] = []
    try:
        for future in concurrent.futures.as_completed(futures):
            if future.cancelled():
                continue
            outcome = future.result()
            if outcome.rate_limited:
                blocked_runs.extend(_blocked_runs_of([outcome]))
                _cancel_futures(futures)
            elif outcome.record is not None:
                new_records.append(outcome.record)
    except Exception:
        stop_event.set()
        _cancel_futures(futures)
        raise
    return new_records, blocked_runs


def _run_concurrent(
    pending: Sequence[_PlannedRun],
    concurrency: int,
    context: _ExecutionContext,
) -> tuple[list[CheckpointRecord], list[RunKey]]:
    """Execute pending runs using a ThreadPoolExecutor with a shared stop flag."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(_execute_single_run, planned, context)
            for planned in pending
        ]
        return _collect_concurrent_outcomes(futures, context.stop_event)


def _execute_pending_runs(
    pending_runs: Sequence[_PlannedRun],
    *,
    concurrency: int,
    context: _ExecutionContext,
) -> tuple[list[CheckpointRecord], list[RunKey]]:
    """Execute pending runs sequentially or concurrently based on concurrency."""
    if not pending_runs:
        return [], []
    if concurrency == 1:
        return _run_sequential(pending_runs, context)
    return _run_concurrent(pending_runs, concurrency, context)


def _write_and_render_report(
    report: AggregateReport,
    output_dir: Path,
    out_stream: TextIO,
    err_stream: TextIO,
) -> bool:
    """Write aggregate JSON report to disk and render the plain-ASCII summary table."""
    try:
        write_report(report, output_dir / REPORT_FILENAME)
    except OSError as exc:
        _write_line(err_stream, f"Error: failed to write report: {exc}")
        return False
    out_stream.write(render_comparison_table(report))
    return True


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
    out_stream = RedactingStream(stdout if stdout is not None else sys.stdout)
    err_stream = RedactingStream(stderr if stderr is not None else sys.stderr)

    args, parse_exit = _parse_cli_args(argv, out_stream, err_stream)
    if parse_exit is not None or args is None:
        return parse_exit if parse_exit is not None else EXIT_ERROR

    with contextlib.ExitStack() as stack:
        try:
            resources = _run_preflight(
                args,
                repo_root=repo_root,
                adapter_resolver=adapter_resolver if adapter_resolver is not None else get_adapter,
                judge_resolver=judge_resolver,
            )
            store = CheckpointStore(resources.output_dir)
            fingerprint = _invocation_fingerprint(args, resources)
            # The users lock is held from here until the report is written.
            run_state = stack.enter_context(
                open_run_state(
                    store,
                    fingerprint,
                    no_resume=args.no_resume,
                    cli_max_runs=args.max_runs,
                )
            )
        except (
            AdapterError,
            JudgeError,
            CaseLoadError,
            CheckpointError,
            ValueError,
            ScaffoldError,
            OSError,
        ) as exc:
            _write_line(err_stream, f"Error: {exc}")
            return EXIT_ERROR
        return _run_invocation(
            args,
            resources,
            store,
            run_state,
            stage_fn=stage_fn,
            out_stream=out_stream,
            err_stream=err_stream,
        )


def _run_invocation(
    args: argparse.Namespace,
    resources: _PreflightResources,
    store: CheckpointStore,
    run_state: RunState,
    *,
    stage_fn: Callable[..., StagedWorkspace] | None,
    out_stream: TextIO,
    err_stream: TextIO,
) -> int:
    """Execute the pending runs of an invocation whose run folder is open and write the report."""
    try:
        completed = _initialize_checkpoint(
            store,
            no_resume=args.no_resume,
            retry_errors=args.retry_errors,
        )
    except (CheckpointError, OSError, ValueError) as exc:
        _write_line(err_stream, f"Error: {exc}")
        return EXIT_ERROR
    skipped_cases, planned_runs = _plan_invocation_runs(
        resources.cases, resources.adapters, args
    )
    pending_runs = [item for item in planned_runs if item.run_key not in completed]
    try:
        pending_runs, cut_runs = split_by_run_cap(store, run_state, pending_runs)
    except (CheckpointError, OSError, ValueError) as exc:
        _write_line(err_stream, f"Error: {exc}")
        return EXIT_ERROR
    if cut_runs:
        _write_line(
            err_stream,
            f"{len(cut_runs)} planned runs were not executed: --max-runs "
            f"{run_state.max_runs} caps finished runs across all resumes of this folder.",
        )

    context = _ExecutionContext(
        resolve_stage=stage_fn if stage_fn is not None else stage_workspace,
        repo_root=resources.repo_root,
        timeout_seconds=args.timeout,
        keep_temp=args.keep_temp,
        judge=resources.judge,
        store=store,
        stop_event=threading.Event(),
        opencode_config=args.opencode_config,
    )
    try:
        new_records, blocked_runs = _execute_pending_runs(
            pending_runs,
            concurrency=args.concurrency,
            context=context,
        )
    except (AdapterError, JudgeError, ScaffoldError, CheckpointError, OSError) as exc:
        _write_line(err_stream, f"Error: {exc}")
        return EXIT_ERROR

    for record in new_records:
        completed[record.run_key] = record
    if cut_runs and args.retry_errors:
        try:
            _keep_errored_records_of_cut_runs(store, cut_runs, completed)
        except (CheckpointError, OSError, ValueError) as exc:
            _write_line(err_stream, f"Error: {exc}")
            return EXIT_ERROR

    scoped_records = [
        completed[item.run_key] for item in planned_runs if item.run_key in completed
    ]
    report = build_aggregate_report(
        scoped_records,
        threshold=args.threshold,
        skipped_cases=skipped_cases,
        blocked_runs=tuple(blocked_runs),
        runs_not_executed=len(cut_runs),
    )
    if not _write_and_render_report(report, resources.output_dir, out_stream, err_stream):
        return EXIT_ERROR

    if blocked_runs:
        return EXIT_RATE_LIMITED
    if cut_runs:
        return EXIT_BELOW_THRESHOLD  # An incomplete suite: the cap left planned runs unexecuted.
    return EXIT_PASS if report.meets_threshold else EXIT_BELOW_THRESHOLD


def _keep_errored_records_of_cut_runs(
    store: CheckpointStore,
    cut_runs: Sequence[_PlannedRun],
    completed: dict[RunKey, CheckpointRecord],
) -> None:
    """Put back the errored record of each retry that the cap cut, so the report keeps it."""
    unfiltered = store.load_completed()
    for planned in cut_runs:
        record = unfiltered.get(planned.run_key)
        if record is not None:
            completed[planned.run_key] = record
