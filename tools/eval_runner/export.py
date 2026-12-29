"""Export clean multi-harness eval checkpoints to grouping/verdict JSON."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from .checkpoint import (
    CHECKPOINT_FILENAME,
    CheckpointError,
    CheckpointStore,
)
from .contracts import CheckpointRecord, RunKey, is_trace_error
from .manifest import (
    ManifestError,
    seal_directory,
    validate_seal_target,
    verify_directory,
    write_atomic_ascii_text,
)
from .outcomes import (
    CATEGORY_FORMAT_MISMATCH,
    CATEGORY_INFRASTRUCTURE,
    CATEGORY_UNSCORED,
    categorize_record,
)
from .redact import RedactingStream, install_excepthook, redact_data, sanitize_ascii
from .report import REPORT_FILENAME

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_ERROR = 2

_VALID_ARMS = ("with", "without")
_VALID_TARGETS = ("grouping", "verdict")
_START_STATUS = "started"
_START_RECORD_KEYS = frozenset({"run_key", "timestamp", "status"})
_BLOCKED_CATEGORIES = frozenset((CATEGORY_INFRASTRUCTURE, CATEGORY_FORMAT_MISMATCH))
_LINE_PARSE_ERRORS = (
    json.JSONDecodeError,
    KeyError,
    TypeError,
    ValueError,
    AttributeError,
    OverflowError,
    RecursionError,
)


class ExportError(Exception):
    """Raised when checkpoint export cannot proceed."""

    def __init__(self, message: str, *, exit_code: int = EXIT_ERROR) -> None:
        """Store a redacted ASCII error message paired with its CLI exit code."""
        super().__init__(sanitize_ascii(message))
        self.exit_code = exit_code


@dataclass(frozen=True)
class ExportResult:
    """Summary of an eval checkpoint export run."""

    output_path: Path
    harness: str
    arm: str
    exported_runs: int
    dropped_runs: int
    cases_count: int
    unscored_runs: int = 0
    runs_not_executed: int = 0


@dataclass(frozen=True)
class _CheckpointState:
    """Decoded checkpoint state holding latest finished records and uncompleted starts."""

    records_by_key: dict[RunKey, CheckpointRecord]
    uncompleted_started: set[RunKey]


def _run_label(run_key: RunKey) -> str:
    """Return a redacted ASCII run label formatted as case/harness/arm#index."""
    return sanitize_ascii(
        f"{run_key.case_id}/{run_key.harness}/{run_key.arm}#{run_key.run_index}"
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for eval checkpoint export."""
    parser = argparse.ArgumentParser(
        prog="tools.eval_runner.export",
        description="Export clean eval checkpoint records to grouping/verdict JSON.",
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    export_parser = subparsers.add_parser(
        "export",
        help="Export clean eval checkpoint records to grouping/verdict JSON.",
    )
    export_parser.add_argument(
        "--checkpoint-dir",
        required=True,
        help="Directory containing checkpoint.jsonl.",
    )
    export_parser.add_argument(
        "--output",
        required=True,
        help="Output JSON file path.",
    )
    export_parser.add_argument(
        "--harness",
        default=None,
        help="Optional harness name filter (required if multiple harnesses exist).",
    )
    export_parser.add_argument(
        "--arm",
        choices=_VALID_ARMS,
        required=True,
        help="Ablation arm to export ('with' or 'without').",
    )
    export_parser.add_argument(
        "--drop-blocked",
        action="store_true",
        help="Drop blocked, errored, and uncompleted runs instead of refusing export.",
    )
    export_parser.add_argument(
        "--seal",
        action="store_true",
        help="Seal exported artifacts with a manifest after exporting.",
    )
    export_parser.add_argument(
        "--target",
        choices=_VALID_TARGETS,
        default=None,
        help="Optional downstream script compatibility target ('grouping' or 'verdict').",
    )

    verify_parser = subparsers.add_parser(
        "verify",
        help="Verify an exported run directory against manifest.json.",
    )
    verify_parser.add_argument(
        "directory",
        help="Exported run directory containing manifest.json.",
    )
    return parser


def _parse_start_record(data: dict[str, Any]) -> RunKey:
    """Validate a checkpoint start record dict and return its RunKey."""
    if set(data) != _START_RECORD_KEYS:
        raise ValueError(
            "start record must have exactly the keys run_key, timestamp, status"
        )
    if data["status"] != _START_STATUS:
        raise ValueError(f'start record status must be "{_START_STATUS}"')
    if not isinstance(data["timestamp"], str) or not data["timestamp"]:
        raise ValueError("start record timestamp must be a non-empty string")
    return RunKey.from_dict(data["run_key"])


def _parse_checkpoint_line(
    line_no: int,
    line_text: str,
    checkpoint_path: Path,
) -> tuple[RunKey | None, CheckpointRecord | None]:
    """Parse one non-empty checkpoint line into a start key or finished record."""
    try:
        line_text.encode("utf-8")
    except UnicodeEncodeError:
        raise ExportError(
            f"corrupt checkpoint entry on line {line_no} of {checkpoint_path}: "
            "line is not valid UTF-8"
        ) from None
    try:
        data = json.loads(line_text)
        if not isinstance(data, dict):
            raise ValueError("checkpoint entry must be a JSON object")
        if "status" in data:
            return _parse_start_record(data), None
        return None, CheckpointRecord.from_dict(data)
    except _LINE_PARSE_ERRORS as exc:
        raise ExportError(
            f"corrupt checkpoint entry on line {line_no} of {checkpoint_path}: {exc}"
        ) from exc


def _read_checkpoint_lines(checkpoint_dir: Path) -> tuple[Path, list[tuple[int, str]]]:
    """Read non-empty numbered lines from checkpoint.jsonl under the store lock."""
    checkpoint_path = checkpoint_dir / CHECKPOINT_FILENAME
    if not checkpoint_dir.is_dir():
        raise ExportError(f"missing checkpoint directory for {checkpoint_path}")
    store = CheckpointStore(checkpoint_dir)
    try:
        with store.locked():
            if not store.checkpoint_path.is_file():
                raise ExportError(f"missing checkpoint file: {store.checkpoint_path}")
            with store.checkpoint_path.open(
                encoding="utf-8", errors="surrogateescape", newline=""
            ) as handle:
                raw_text = handle.read()
    except (CheckpointError, OSError) as exc:
        raise ExportError(
            f"failed to read checkpoint file {checkpoint_path}: {exc}"
        ) from exc

    non_empty_lines = [
        (line_no, raw_line.strip())
        for line_no, raw_line in enumerate(raw_text.split("\n"), start=1)
        if raw_line.strip()
    ]
    if not non_empty_lines:
        raise ExportError(f"checkpoint file is empty: {store.checkpoint_path}")
    return store.checkpoint_path, non_empty_lines


def _load_checkpoint_state(checkpoint_dir: Path) -> _CheckpointState:
    """Read checkpoint.jsonl under store lock with last-record-wins and start tracking."""
    checkpoint_path, non_empty_lines = _read_checkpoint_lines(checkpoint_dir)
    records_by_key: dict[RunKey, CheckpointRecord] = {}
    uncompleted_started: set[RunKey] = set()
    for line_no, line_text in non_empty_lines:
        start_key, record = _parse_checkpoint_line(line_no, line_text, checkpoint_path)
        if start_key is not None:
            uncompleted_started.add(start_key)
        elif record is not None:
            records_by_key[record.run_key] = record
            uncompleted_started.discard(record.run_key)
    return _CheckpointState(records_by_key, uncompleted_started)


def _read_runs_not_executed(checkpoint_dir: Path) -> int:
    """Validate aggregate-report.json if present and return runs_not_executed (> 0)."""
    report_path = checkpoint_dir / REPORT_FILENAME
    if not report_path.exists():
        return 0
    try:
        report_doc = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExportError(f"corrupt {REPORT_FILENAME} at {report_path}: {exc}") from exc
    if not isinstance(report_doc, dict):
        raise ExportError(
            f"invalid {REPORT_FILENAME} at {report_path}: expected JSON object"
        )
    summary = report_doc.get("summary")
    if summary is None:
        return 0
    if not isinstance(summary, dict):
        raise ExportError(
            f"invalid {REPORT_FILENAME} at {report_path}: summary must be an object"
        )
    raw_value = summary.get("runs_not_executed")
    if isinstance(raw_value, int) and not isinstance(raw_value, bool) and raw_value > 0:
        return raw_value
    return 0


def _select_harness(state: _CheckpointState, requested_harness: str | None) -> str:
    """Resolve the single harness to export or raise ExportError."""
    harnesses = sorted(
        {rk.harness for rk in state.records_by_key}
        | {rk.harness for rk in state.uncompleted_started}
    )
    if requested_harness is not None:
        if not requested_harness or requested_harness not in harnesses:
            available = ", ".join(harnesses) if harnesses else "none"
            raise ExportError(
                f"harness {requested_harness!r} not found in checkpoint "
                f"(available: {available})"
            )
        return requested_harness
    if len(harnesses) > 1:
        raise ExportError(
            f"multiple harnesses found in checkpoint ({', '.join(harnesses)}); "
            "select one with --harness"
        )
    if not harnesses:
        raise ExportError("no harnesses found in checkpoint")
    return harnesses[0]


def _is_blocked_record(record: CheckpointRecord) -> bool:
    """Return True when a finished record is blocked or errored."""
    if categorize_record(record) in _BLOCKED_CATEGORIES:
        return True
    if is_trace_error(record.trace):
        return True
    return record.trace.http_error is not None


def _is_unscored_record(record: CheckpointRecord) -> bool:
    """Return True when a clean record has no scored grader results."""
    return (
        categorize_record(record) == CATEGORY_UNSCORED
        or record.unscored
        or record.score is None
    )


def _sort_key_for_run(run_key: RunKey) -> tuple[str, int, str]:
    """Return deterministic ordering key within a (harness, arm) slice."""
    return (run_key.case_id, run_key.run_index, run_key.judge)


def _format_refusal_message(
    blocked_keys: Sequence[RunKey],
    runs_not_executed: int,
) -> str:
    """Build a redacted ASCII refusal message listing blocked runs and unexecuted counts."""
    parts: list[str] = []
    if blocked_keys:
        labels = ", ".join(_run_label(rk) for rk in blocked_keys)
        parts.append(f"blocked/errored/uncompleted runs: {labels}")
    if runs_not_executed > 0:
        parts.append(
            f"runs_not_executed={runs_not_executed} recorded in {REPORT_FILENAME}"
        )
    return sanitize_ascii(
        "refusing export (" + "; ".join(parts) + "); pass --drop-blocked to omit blocked runs"
    )


def _classify_slice(
    state: _CheckpointState,
    harness: str,
    arm: str,
) -> tuple[list[CheckpointRecord], list[RunKey]]:
    """Partition (harness, arm) records into sorted clean records and blocked keys."""
    slice_records = sorted(
        (
            rec
            for rk, rec in state.records_by_key.items()
            if rk.harness == harness and rk.arm == arm
        ),
        key=lambda rec: _sort_key_for_run(rec.run_key),
    )
    slice_uncompleted = {
        rk
        for rk in state.uncompleted_started
        if rk.harness == harness and rk.arm == arm
    }
    if not slice_records and not slice_uncompleted:
        raise ExportError(f"no runs found for harness {harness!r} and arm {arm!r}")

    clean_records: list[CheckpointRecord] = []
    blocked_set = set(slice_uncompleted)
    for record in slice_records:
        if record.run_key in slice_uncompleted or _is_blocked_record(record):
            blocked_set.add(record.run_key)
        else:
            clean_records.append(record)

    return clean_records, sorted(blocked_set, key=_sort_key_for_run)


def _validate_export_slice(
    clean_records: Sequence[CheckpointRecord],
    blocked_keys: Sequence[RunKey],
    runs_not_executed: int,
    *,
    drop_blocked: bool,
    target: str | None = None,
) -> None:
    """Enforce blocked-run, non-empty, and target-compatibility gating before writing."""
    if not drop_blocked and (blocked_keys or runs_not_executed > 0):
        raise ExportError(
            _format_refusal_message(blocked_keys, runs_not_executed),
            exit_code=EXIT_REFUSED,
        )
    if not clean_records:
        raise ExportError(
            "refusing export: zero clean runs remain after dropping blocked runs",
            exit_code=EXIT_REFUSED,
        )
    if target == "verdict":
        unscored_keys = [
            rec.run_key for rec in clean_records if _is_unscored_record(rec)
        ]
        if unscored_keys:
            labels = ", ".join(_run_label(rk) for rk in unscored_keys)
            raise ExportError(
                f"refusing export for target 'verdict' due to unscored run(s): {labels} "
                "(eval_verdict.py ignores scored=false and counts them as failures)",
                exit_code=EXIT_REFUSED,
            )


def _build_export_payload(
    clean_records: Sequence[CheckpointRecord],
) -> tuple[dict[str, Any], int, int]:
    """Map clean records into grouping/verdict cases[].arms.with[] payload."""
    cases_by_id: dict[str, list[dict[str, bool]]] = defaultdict(list)
    unscored_count = 0
    for record in clean_records:
        if _is_unscored_record(record):
            cases_by_id[record.run_key.case_id].append(
                {"passed": False, "scored": False}
            )
            unscored_count += 1
            continue
        if not isinstance(record.passed, bool):
            raise ExportError(
                f"refusing export: run {_run_label(record.run_key)} has non-boolean passed value",
                exit_code=EXIT_REFUSED,
            )
        cases_by_id[record.run_key.case_id].append({"passed": record.passed})

    cases_payload = [
        {
            "name": case_id,
            "arms": {"with": cases_by_id[case_id]},
        }
        for case_id in sorted(cases_by_id)
    ]
    return {"cases": cases_payload}, len(cases_payload), unscored_count


def _write_atomic_ascii_json(payload: dict[str, Any], output_path: Path) -> None:
    """Redact payload and write pure-ASCII JSON atomically to output_path."""
    serialized = (
        json.dumps(redact_data(payload), indent=2, sort_keys=True, ensure_ascii=True)
        + "\n"
    )
    try:
        write_atomic_ascii_text(output_path, serialized, ".export-")
    except OSError as exc:
        raise ExportError(f"failed to write export file {output_path}: {exc}") from exc


def _is_directory_output(output: Path | str) -> bool:
    """Return True when --output names a directory target rather than a file path."""
    raw_output = str(output)
    return raw_output.endswith(("/", "\\")) or Path(output).is_dir()


def _resolve_output_path(output: Path | str, harness: str, arm: str) -> Path:
    """Resolve directory-style --output targets to <dir>/<harness>-<arm>.json."""
    out_path = Path(output)
    if _is_directory_output(output):
        if (
            not harness
            or harness in (".", "..")
            or "/" in harness
            or "\\" in harness
            or "\x00" in harness
            or Path(harness).name != harness
        ):
            raise ExportError(f"invalid harness path component: {harness!r}")
        return out_path / f"{harness}-{arm}.json"
    return out_path


def export_checkpoint(
    checkpoint_dir: Path | str,
    output: Path | str,
    *,
    harness: str | None = None,
    arm: str,
    drop_blocked: bool = False,
    target: str | None = None,
    output_validator: Callable[[Path], None] | None = None,
) -> ExportResult:
    """Export clean runs from a checkpoint directory to grouping/verdict JSON."""
    if arm not in _VALID_ARMS:
        raise ExportError(f"invalid arm {arm!r}: expected 'with' or 'without'")
    if target is not None and target not in _VALID_TARGETS:
        raise ExportError(
            f"invalid target {target!r}: expected 'grouping' or 'verdict'"
        )

    cp_dir = Path(checkpoint_dir)
    state = _load_checkpoint_state(cp_dir)
    runs_not_executed = _read_runs_not_executed(cp_dir)
    selected_harness = _select_harness(state, harness)
    out_path = _resolve_output_path(output, selected_harness, arm)
    clean_records, blocked_keys = _classify_slice(state, selected_harness, arm)
    _validate_export_slice(
        clean_records,
        blocked_keys,
        runs_not_executed,
        drop_blocked=drop_blocked,
        target=target,
    )
    payload, cases_count, unscored_count = _build_export_payload(clean_records)
    if output_validator is not None:
        output_validator(out_path)
    _write_atomic_ascii_json(payload, out_path)
    return ExportResult(
        output_path=out_path,
        harness=selected_harness,
        arm=arm,
        exported_runs=len(clean_records),
        dropped_runs=len(blocked_keys),
        cases_count=cases_count,
        unscored_runs=unscored_count,
        runs_not_executed=runs_not_executed,
    )


def _prepare_argv(argv: Sequence[str] | None) -> list[str]:
    """Pre-route default CLI invocation to the export subcommand when appropriate."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv and raw_argv[0] not in ("export", "verify", "-h", "--help"):
        return ["export", *raw_argv]
    return raw_argv


def _parse_cli_args(
    argv: Sequence[str] | None,
    out_stream: TextIO,
    err_stream: TextIO,
) -> tuple[argparse.Namespace | None, int | None]:
    """Parse CLI args with argparse output sanitized to ASCII and redacted."""
    parser = build_parser()
    routed_argv = _prepare_argv(argv)
    cap_out = io.StringIO()
    cap_err = io.StringIO()
    try:
        with contextlib.redirect_stdout(cap_out), contextlib.redirect_stderr(cap_err):
            args = parser.parse_args(routed_argv)
    except SystemExit as exc:
        out_text = cap_out.getvalue()
        err_text = cap_err.getvalue()
        if out_text:
            out_stream.write(sanitize_ascii(out_text))
        if err_text:
            err_stream.write(sanitize_ascii(err_text))
        code = exc.code
        if code is None or code == 0:
            return None, EXIT_OK
        return None, EXIT_ERROR
    return args, None


def _handle_verify(
    directory: str,
    out_stream: TextIO,
    err_stream: TextIO,
) -> int:
    """Execute the verify subcommand and write its status line."""
    ok, message = verify_directory(directory)
    sanitized = sanitize_ascii(message)
    if ok:
        out_stream.write(f"{sanitized}\n")
        return EXIT_OK
    err_stream.write(f"Error: {sanitized}\n")
    return EXIT_REFUSED


def _seal_preview_path(output: str, harness: str | None, arm: str) -> Path:
    """Return a Path suitable for pre-export seal target validation."""
    if _is_directory_output(output):
        preview_name = f"{harness or 'seal-check'}-{arm}.json"
        return Path(output) / preview_name
    return Path(output)


def _handle_export(
    args: argparse.Namespace,
    out_stream: TextIO,
    err_stream: TextIO,
) -> int:
    """Execute the export subcommand, optionally sealing the output directory."""
    if args.seal:
        try:
            validate_seal_target(
                _seal_preview_path(args.output, args.harness, args.arm)
            )
        except ManifestError as exc:
            err_stream.write(sanitize_ascii(f"Error: {exc}\n"))
            return EXIT_REFUSED

    try:
        result = export_checkpoint(
            args.checkpoint_dir,
            args.output,
            harness=args.harness,
            arm=args.arm,
            drop_blocked=args.drop_blocked,
            target=args.target,
            output_validator=validate_seal_target if args.seal else None,
        )
    except ExportError as exc:
        err_stream.write(sanitize_ascii(f"Error: {exc}\n"))
        return exc.exit_code
    except ManifestError as exc:
        err_stream.write(sanitize_ascii(f"Error: {exc}\n"))
        return EXIT_REFUSED

    manifest_path: Path | None = None
    if args.seal:
        try:
            manifest_path = seal_directory(result.output_path.parent)
        except ManifestError as exc:
            err_stream.write(sanitize_ascii(f"Error: {exc}\n"))
            return EXIT_REFUSED

    if result.dropped_runs > 0:
        err_stream.write(
            sanitize_ascii(
                f"Warning: dropped {result.dropped_runs} blocked/errored runs.\n"
            )
        )
    if args.drop_blocked and result.runs_not_executed > 0:
        err_stream.write(
            sanitize_ascii(
                f"Warning: {REPORT_FILENAME} recorded "
                f"runs_not_executed={result.runs_not_executed}.\n"
            )
        )
    if result.unscored_runs > 0 and args.target is None:
        err_stream.write(
            sanitize_ascii(
                f"Warning: exported {result.unscored_runs} unscored clean run(s) "
                "as scored=false; eval_grouping.py skips them, whereas "
                "eval_verdict.py counts them as failures "
                "(pass --target verdict to refuse unscored runs).\n"
            )
        )
    summary = (
        f"Exported {result.exported_runs} runs across {result.cases_count} cases "
        f"({result.harness}/{result.arm}) to {result.output_path}"
    )
    if manifest_path is not None:
        summary += f" (sealed {manifest_path})"
    out_stream.write(sanitize_ascii(summary + "\n"))
    return EXIT_OK


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """CLI entry point for checkpoint export."""
    out_stream = RedactingStream(stdout if stdout is not None else sys.stdout)
    err_stream = RedactingStream(stderr if stderr is not None else sys.stderr)

    args, parse_exit = _parse_cli_args(argv, out_stream, err_stream)
    if parse_exit is not None or args is None:
        return parse_exit if parse_exit is not None else EXIT_ERROR

    if args.subcommand == "verify":
        return _handle_verify(args.directory, out_stream, err_stream)
    return _handle_export(args, out_stream, err_stream)


if __name__ == "__main__":
    install_excepthook()
    raise SystemExit(main())
