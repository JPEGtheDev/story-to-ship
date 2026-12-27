"""Grader self-test validator: checks deterministic graders against fixture traces.

Each grader markdown file in a graders folder may sit beside a fixture file named like the grader
with a .selftest.json suffix. In a bash-checks folder the fixture is required: each bash check
must sit beside its fixture. The fixture lists traces that must pass and
traces that must fail. This module loads the real deterministic graders,
evaluates every fixture entry without a judge, and reports any expectation
that does not hold. Llm graders are refused because no judge is ever built.
It also checks the patterns of the graders in the selected case folders, with
or without a fixture, for constructs JavaScript cannot run or reads
differently; with --grader it checks only the named graders.

Exit codes: 0 when every expectation holds, 1 when an expectation fails,
2 when a fixture, a grader or an invocation is invalid.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import stat
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .cases import BASH_CHECKS_FOLDER, GRADERS_FOLDER, CaseLoadError, _load_grader
from .contracts import CanonicalTrace, GraderSpec, ToolInvocation
from .graders import evaluate_grader
from .js_patterns import grader_findings
from .redact import install_excepthook, redact_strings, redact_text

PROGRAM = "grader-selftest"
FIXTURE_SUFFIX = ".selftest.json"
GRADER_SUFFIX = ".md"
FIXTURE_SCHEMA_VERSION = "1"
EXPECTATION_KINDS = ("must_pass", "must_fail")
FIXTURE_KEYS = frozenset({"schema_version", "must_pass", "must_fail"})
ENTRY_KEYS = frozenset({"label", "trace"})
TRACE_KEYS = frozenset(
    {
        "case_id",
        "harness",
        "arm",
        "exit_status",
        "tool_invocations",
        "assistant_final_message",
        "full_trace_text",
        "rate_limited",
        "timed_out",
        "workspace_snapshot",
        "duration_seconds",
    }
)
INVOCATION_KEYS = frozenset({"tool", "input"})
DEFAULT_HARNESS = "selftest"
EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_INVALID = 2


class SelfTestError(Exception):
    """A fixture, grader or invocation problem that makes the run exit two."""


class _UsageError(Exception):
    """An argument problem reported by the argument parser instead of exiting."""


class _Parser(argparse.ArgumentParser):
    """Argument parser that raises _UsageError so main can emit JSON on bad flags."""

    def error(self, message: str) -> None:
        raise _UsageError(message)


@dataclass(frozen=True)
class Target:
    """One grader markdown file and the fixture file that tests it."""

    grader_path: Path
    fixture_path: Path


@dataclass(frozen=True)
class Expectation:
    """One fixture entry: the trace, its label and whether it must pass or fail."""

    kind: str
    label: str
    trace: CanonicalTrace


@dataclass
class Report:
    """Everything one run found: per-entry results, errors and grader count."""

    results: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    graders_checked: int = 0


def _ascii(text: str) -> str:
    """Return text with every non-ASCII character escaped."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


def _escape_controls(text: str) -> str:
    """Return text with every control character shown as a backslash sequence."""
    named = {"\n": "\\n", "\r": "\\r", "\t": "\\t"}
    out: list[str] = []
    for char in text:
        code = ord(char)
        if char in named:
            out.append(named[char])
        elif code < 32 or code == 127:
            out.append(f"\\x{code:02x}")
        else:
            out.append(char)
    return "".join(out)


def _stat_mode(path: Path) -> int | None:
    """Return st_mode for path, or None when path does not exist.

    Python 3.14 pathlib returns False for every OSError from is_dir() and
    is_file(), so callers use os.stat() and let errors such as EACCES or
    ENAMETOOLONG propagate.
    """
    try:
        return os.stat(path).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return None


def _is_dir(path: Path) -> bool:
    """Return True when path is a directory, propagating unexpected OSError."""
    mode = _stat_mode(path)
    return mode is not None and stat.S_ISDIR(mode)


def _is_file(path: Path) -> bool:
    """Return True when path is a regular file, propagating unexpected OSError."""
    mode = _stat_mode(path)
    return mode is not None and stat.S_ISREG(mode)


def default_eval_dir() -> Path:
    """Return the repository evals directory, found from this module's location."""
    return Path(os.path.abspath(__file__)).parents[2] / "evals"


def build_parser() -> argparse.ArgumentParser:
    """Build the command line parser for the self-test validator."""
    parser = _Parser(prog=PROGRAM, description="Check grader self-test fixtures.")
    parser.add_argument("--eval-dir", default=None, help="eval case root (default: repo evals/)")
    parser.add_argument("--case", action="append", default=[], metavar="PATTERN",
                        help="case directory name glob; repeatable")
    parser.add_argument("--grader", action="append", default=[], metavar="PATH",
                        help="grader .md or .selftest.json path; repeatable")
    parser.add_argument("--json", action="store_true", help="print one JSON object")
    return parser


def _grader_beside(fixture_path: Path) -> Path:
    """Return the grader markdown path that pairs with a fixture file."""
    stem = fixture_path.name[: -len(FIXTURE_SUFFIX)]
    return fixture_path.with_name(stem + GRADER_SUFFIX)


def _fixture_beside(grader_path: Path) -> Path:
    """Return the fixture path that pairs with a grader markdown file."""
    stem = grader_path.name[: -len(GRADER_SUFFIX)]
    return grader_path.with_name(stem + FIXTURE_SUFFIX)


def _matches_case(case_dir: Path, patterns: Sequence[str]) -> bool:
    """Return True when no pattern is given or the directory name matches one."""
    if not patterns:
        return True
    return any(fnmatch.fnmatchcase(case_dir.name, pattern) for pattern in patterns)


def _case_dirs(eval_dir: Path) -> list[Path]:
    """Return every direct child of eval_dir that has a graders or a bash-checks folder."""
    return [
        case
        for case in sorted(eval_dir.iterdir())
        if _is_dir(case / GRADERS_FOLDER) or os.path.lexists(case / BASH_CHECKS_FOLDER)
    ]


def _pairs_in_folder(folder: Path, every_grader_needs_fixture: bool) -> tuple[list[Target], list[str]]:
    """Pair each fixture in a grader folder with its grader; report orphans.

    A grader in bash-checks with no fixture is an error; in graders a fixture is optional.
    """
    targets: list[Target] = []
    errors: list[str] = []
    for fixture in sorted(folder.iterdir()):
        if not fixture.name.endswith(FIXTURE_SUFFIX) or not _is_file(fixture):
            continue
        grader = _grader_beside(fixture)
        if _is_file(grader):
            targets.append(Target(grader, fixture))
        else:
            errors.append(f"{fixture}: fixture has no grader {grader.name}")
    if every_grader_needs_fixture:
        for grader in sorted(folder.glob("*.md")):
            if not _is_file(grader):
                errors.append(f"{grader}: bash-checks entry is not a regular file")
            elif not _is_file(_fixture_beside(grader)):
                errors.append(f"{grader}: no fixture {_fixture_beside(grader).name} beside the bash check")
    return targets, errors


def _name_clashes(case: Path, file_names: Sequence[str]) -> list[str]:
    """Report each check name that graders and bash-checks of one case both use."""
    errors: list[str] = []
    for name in file_names:
        grader = case / GRADERS_FOLDER / name
        check = case / BASH_CHECKS_FOLDER / name
        if os.path.lexists(grader) and os.path.lexists(check):
            errors.append(f"{check}: the check name is also used by {grader}")
    return errors


def _discover_case(case: Path) -> tuple[list[Target], list[str]]:
    """Pair the fixtures of one case folder across its graders and bash-checks folders."""
    targets: list[Target] = []
    errors: list[str] = []
    graders = case / GRADERS_FOLDER
    if _is_dir(graders):
        found, orphans = _pairs_in_folder(graders, False)
        targets.extend(found)
        errors.extend(orphans)
    bash_checks = case / BASH_CHECKS_FOLDER
    if not os.path.lexists(bash_checks):
        return targets, errors
    if not _is_dir(bash_checks):
        errors.append(f"{bash_checks}: bash-checks must be a folder")
        return targets, errors
    if not any(graders.glob("*.md")):
        errors.append(f"{graders}: a case with bash-checks needs at least one graders/*.md file")
    errors.extend(_name_clashes(case, sorted(path.name for path in bash_checks.glob("*.md"))))
    found, orphans = _pairs_in_folder(bash_checks, True)
    targets.extend(found)
    errors.extend(orphans)
    return targets, errors


def _discover(eval_dir: Path, patterns: Sequence[str]) -> tuple[list[Target], list[str]]:
    """Find every fixture in the case folders selected by the case patterns."""
    cases = _case_dirs(eval_dir)
    if patterns and not any(_matches_case(case, patterns) for case in cases):
        return [], [f"no case matched --case {', '.join(patterns)}"]
    targets: list[Target] = []
    errors: list[str] = []
    for case in cases:
        if _matches_case(case, patterns):
            found, orphans = _discover_case(case)
            targets.extend(found)
            errors.extend(orphans)
    return targets, errors


def _explicit_target(raw: str) -> Target:
    """Resolve one --grader path, which may name the grader or its fixture."""
    path = Path(os.path.abspath(raw))
    if path.name.endswith(FIXTURE_SUFFIX):
        grader, fixture = _grader_beside(path), path
    elif path.name.endswith(GRADER_SUFFIX):
        grader, fixture = path, _fixture_beside(path)
    else:
        raise SelfTestError(f"--grader needs a .md or {FIXTURE_SUFFIX} path: {raw}")
    if grader.parent.name not in (GRADERS_FOLDER, BASH_CHECKS_FOLDER):
        raise SelfTestError(f"grader must sit in a graders folder or a bash-checks folder: {raw}")
    if not _is_file(grader):
        raise SelfTestError(f"no grader file for --grader {raw}")
    if not _is_file(fixture):
        raise SelfTestError(f"no fixture {fixture.name} beside {grader.name}")
    return Target(grader, fixture)


def _explicit_targets(
    raw_paths: Sequence[str], patterns: Sequence[str]
) -> tuple[list[Target], list[str]]:
    """Resolve every --grader path, dropping duplicates and case-filtered graders."""
    chosen: dict[str, Target] = {}
    errors: list[str] = []
    for raw in raw_paths:
        try:
            target = _explicit_target(raw)
        except SelfTestError as exc:
            errors.append(str(exc))
            continue
        except OSError as exc:
            errors.append(f"cannot read --grader {raw}: {exc}")
            continue
        if _matches_case(target.grader_path.parent.parent, patterns):
            chosen.setdefault(str(target.grader_path), target)
    clashes: list[str] = []
    for target in chosen.values():
        path = target.grader_path
        clashes.extend(_name_clashes(path.parent.parent, [path.name]))
    errors.extend(dict.fromkeys(clashes))
    return list(chosen.values()), errors


def select_targets(
    eval_dir: Path, patterns: Sequence[str], grader_paths: Sequence[str]
) -> tuple[list[Target], list[str]]:
    """Return the grader targets to run, sorted by grader path, plus discovery errors."""
    if grader_paths:
        targets, errors = _explicit_targets(grader_paths, patterns)
    else:
        targets, errors = _discover(eval_dir, patterns)
    if not targets and not errors:
        errors.append(f"no grader fixtures selected under {eval_dir}")
    return sorted(targets, key=lambda target: str(target.grader_path)), errors


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object from its pairs, refusing any key that appears twice."""
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise SelfTestError(f"fixture has duplicate key {key!r}")
        obj[key] = value
    return obj


def _load_fixture_data(fixture_path: Path) -> Any:
    """Read and parse a fixture file as UTF-8 JSON with no repeated object keys."""
    try:
        text = fixture_path.read_bytes().decode("utf-8")
        return json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except ValueError as exc:
        raise SelfTestError(f"fixture is not valid UTF-8 JSON: {exc}") from exc


def _require_object(value: Any, where: str) -> dict[str, Any]:
    """Return value when it is a JSON object, else raise."""
    if not isinstance(value, dict):
        raise SelfTestError(f"{where} must be a JSON object")
    return value


def _reject_unknown(obj: dict[str, Any], allowed: frozenset[str], where: str) -> None:
    """Raise when obj holds a key outside the allowed set."""
    unknown = sorted(set(obj) - allowed)
    if unknown:
        raise SelfTestError(f"{where} has unknown keys: {', '.join(unknown)}")


def _is_int(value: Any) -> bool:
    """Return True for a JSON integer, which excludes booleans."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    """Return True for a JSON integer or float, which excludes booleans."""
    return _is_int(value) or isinstance(value, float)


def _is_str(value: Any) -> bool:
    """Return True for a string value."""
    return isinstance(value, str)


def _is_bool(value: Any) -> bool:
    """Return True for a boolean value."""
    return isinstance(value, bool)


def _is_snapshot(value: Any) -> bool:
    """Return True for a mapping of file-group name to a mapping of path to text."""
    return isinstance(value, dict) and all(
        isinstance(files, dict) and all(_is_str(text) for text in files.values())
        for files in value.values()
    )


def _field(obj: dict[str, Any], key: str, default: Any, accepts: Any, type_name: str) -> Any:
    """Return obj[key] or default, raising when the value has the wrong type."""
    value = obj.get(key, default)
    if not accepts(value):
        raise SelfTestError(f"trace field {key} must be {type_name}")
    return value


def default_arm(grader_arm: str) -> str:
    """Return the trace arm a fixture gets by default for a grader arm."""
    return "with" if grader_arm == "both" else grader_arm


def _build_invocation(raw: Any) -> ToolInvocation:
    """Build one tool invocation from its fixture object."""
    obj = _require_object(raw, "tool invocation")
    _reject_unknown(obj, INVOCATION_KEYS, "tool invocation")
    if not _is_str(obj.get("tool")):
        raise SelfTestError("tool invocation needs a string tool")
    tool_input = obj.get("input", {})
    if not isinstance(tool_input, dict):
        raise SelfTestError("tool invocation input must be an object")
    return ToolInvocation(tool=obj["tool"], input=dict(tool_input))


def _build_invocations(obj: dict[str, Any]) -> tuple[ToolInvocation, ...]:
    """Build the tuple of tool invocations from a trace object."""
    raw = obj.get("tool_invocations", [])
    if not isinstance(raw, list):
        raise SelfTestError("trace field tool_invocations must be a list")
    return tuple(_build_invocation(item) for item in raw)


def _build_snapshot(obj: dict[str, Any]) -> dict[str, dict[str, str]] | None:
    """Return the workspace snapshot from a trace object, or None when absent."""
    raw = obj.get("workspace_snapshot")
    if raw is None:
        return None
    if not _is_snapshot(raw):
        raise SelfTestError("trace field workspace_snapshot must map names to string files")
    return {name: dict(files) for name, files in raw.items()}


def build_trace(raw: Any, case_id: str, grader: GraderSpec) -> CanonicalTrace:
    """Build a canonical trace from a fixture trace object, filling defaults."""
    obj = _require_object(raw, "trace")
    _reject_unknown(obj, TRACE_KEYS, "trace")
    return CanonicalTrace(
        case_id=_field(obj, "case_id", case_id, _is_str, "a string"),
        harness=_field(obj, "harness", DEFAULT_HARNESS, _is_str, "a string"),
        arm=_field(obj, "arm", default_arm(grader.arm), _is_str, "a string"),
        exit_status=_field(obj, "exit_status", 0, _is_int, "an integer"),
        tool_invocations=_build_invocations(obj),
        assistant_final_message=_field(obj, "assistant_final_message", "", _is_str, "a string"),
        full_trace_text=_field(obj, "full_trace_text", "", _is_str, "a string"),
        rate_limited=_field(obj, "rate_limited", False, _is_bool, "a boolean"),
        timed_out=_field(obj, "timed_out", False, _is_bool, "a boolean"),
        workspace_snapshot=_build_snapshot(obj),
        duration_seconds=float(_field(obj, "duration_seconds", 0.0, _is_number, "a number")),
    )


def _parse_entry(raw: Any, kind: str, case_id: str, grader: GraderSpec) -> Expectation:
    """Validate one fixture entry and build its expectation."""
    where = f"{kind} entry"
    obj = _require_object(raw, where)
    _reject_unknown(obj, ENTRY_KEYS, where)
    label = obj.get("label")
    if not _is_str(label) or not label:
        raise SelfTestError(f"{where} needs a non-empty string label")
    if "trace" not in obj:
        raise SelfTestError(f"{where} {label!r} needs a trace object")
    return Expectation(kind, label, build_trace(obj["trace"], case_id, grader))


def _parse_entries(
    obj: dict[str, Any], kind: str, case_id: str, grader: GraderSpec
) -> list[Expectation]:
    """Validate the non-empty list of entries under one expectation key."""
    if kind not in obj:
        raise SelfTestError(f"fixture is missing {kind}")
    entries = obj[kind]
    if not isinstance(entries, list) or not entries:
        raise SelfTestError(f"{kind} must be a non-empty list")
    return [_parse_entry(item, kind, case_id, grader) for item in entries]


def parse_fixture(data: Any, case_id: str, grader: GraderSpec) -> list[Expectation]:
    """Validate a whole fixture object and return its expectations in file order."""
    obj = _require_object(data, "fixture")
    _reject_unknown(obj, FIXTURE_KEYS, "fixture")
    if obj.get("schema_version") != FIXTURE_SCHEMA_VERSION:
        raise SelfTestError('fixture schema_version must be the string "1"')
    expectations: list[Expectation] = []
    for kind in EXPECTATION_KINDS:
        expectations.extend(_parse_entries(obj, kind, case_id, grader))
    return expectations


def evaluate_expectation(
    grader: GraderSpec, grader_path: str, expectation: Expectation
) -> dict[str, Any]:
    """Run one grader against one expectation and describe the outcome."""
    result = evaluate_grader(grader, expectation.trace)
    if result.skipped or result.passed is None:
        raise SelfTestError(
            f"entry {expectation.label!r} was skipped ({result.details}): invalid fixture"
        )
    expected = "pass" if expectation.kind == "must_pass" else "fail"
    actual = "pass" if result.passed else "fail"
    return {
        "grader": grader_path,
        "label": expectation.label,
        "kind": expectation.kind,
        "expected": expected,
        "actual": actual,
        "ok": expected == actual,
        "details": result.details,
    }


def _check_target(target: Target) -> list[dict[str, Any]]:
    """Load one grader and its fixture, then evaluate every entry."""
    grader_path = str(target.grader_path)
    case_dir = target.grader_path.parent.parent
    grader = _load_grader(target.grader_path, case_dir)
    if grader.grader_type == "llm":
        raise SelfTestError("llm graders are not self-testable: no judge is built here")
    data = _load_fixture_data(target.fixture_path)
    expectations = parse_fixture(data, case_dir.name, grader)
    return [evaluate_expectation(grader, grader_path, item) for item in expectations]


def run_target(target: Target, report: Report) -> None:
    """Check one target and record its results or its error in the report."""
    report.graders_checked += 1
    try:
        report.results.extend(_check_target(target))
    except CaseLoadError as exc:
        report.errors.append(str(exc))
    except SelfTestError as exc:
        report.errors.append(f"{target.grader_path}: {exc}")
    except Exception as exc:  # any internal failure must exit two, never a traceback
        report.errors.append(f"{target.grader_path}: internal error: {type(exc).__name__}: {exc}")


def _grader_files(eval_dir: Path, patterns: Sequence[str]) -> list[Path]:
    """Return every grader markdown file in the selected case folders."""
    return [
        path
        for case in _case_dirs(eval_dir)
        if _matches_case(case, patterns) and _is_dir(case / GRADERS_FOLDER)
        for path in sorted((case / GRADERS_FOLDER).iterdir())
        if path.name.endswith(GRADER_SUFFIX) and _is_file(path)
    ]


def _pattern_errors(paths: Sequence[Path], targets: Sequence[Target]) -> list[str]:
    """Return one error per unportable pattern construct in the grader files.

    A grader that cannot be loaded is one error here only when it has no
    fixture, because run_target reports the fixtured ones.
    """
    fixtured = {target.grader_path for target in targets}
    errors: list[str] = []
    for path in paths:
        try:
            grader = _load_grader(path, path.parent.parent)
            errors.extend(f"{path}: {finding}" for finding in grader_findings(grader))
        except Exception as exc:  # any load failure must exit two, never a traceback
            if path not in fixtured:
                reason = " ".join(str(exc).split())
                errors.append(f"{path}: cannot load grader: {type(exc).__name__}: {reason}")
    return errors


def _eval_dir_from_args(eval_dir_arg: str | None) -> Path:
    """Return the eval directory to scan, made absolute against the caller's cwd."""
    if eval_dir_arg is None:
        return default_eval_dir()
    return Path(os.path.abspath(eval_dir_arg))


def _empty_option_errors(args: argparse.Namespace) -> list[str]:
    """Return one error per option whose value is an empty string."""
    errors: list[str] = []
    if args.eval_dir == "":
        errors.append("--eval-dir must not be empty")
    if "" in args.case:
        errors.append("--case must not be empty")
    if "" in args.grader:
        errors.append("--grader must not be empty")
    return errors


def run_selftest(args: argparse.Namespace) -> Report:
    """Select targets, run every one, and collect results and errors."""
    report = Report()
    empty = _empty_option_errors(args)
    if empty:
        report.errors.extend(empty)
        return report
    try:
        eval_dir = _eval_dir_from_args(args.eval_dir)
        if not _is_dir(eval_dir):
            report.errors.append(f"eval dir is not a directory: {args.eval_dir or eval_dir}")
            return report
        targets, errors = select_targets(eval_dir, args.case, args.grader)
        if args.grader:
            paths = [target.grader_path for target in targets]
        else:
            paths = _grader_files(eval_dir, args.case)
        errors.extend(_pattern_errors(paths, targets))
    except OSError as exc:
        shown = args.eval_dir if args.eval_dir is not None else default_eval_dir()
        report.errors.append(f"cannot read eval dir {shown}: {exc}")
        return report
    report.errors.extend(errors)
    for target in targets:
        run_target(target, report)
    return report


def exit_code_for(report: Report) -> int:
    """Return exit two for any error, else one for any failed expectation, else zero."""
    if report.errors:
        return EXIT_INVALID
    if any(not result["ok"] for result in report.results):
        return EXIT_FAILED
    return EXIT_PASSED


def _summary(report: Report) -> dict[str, int]:
    """Return the counts for the summary line and the JSON summary object."""
    return {
        "checked": len(report.results),
        "failed": sum(1 for result in report.results if not result["ok"]),
        "invalid": len(report.errors),
    }


def render_text(report: Report) -> list[str]:
    """Return the plain-text summary lines, ASCII only, with the summary last."""
    lines: list[str] = []
    for result in report.results:
        status = "ok" if result["ok"] else "FAIL"
        lines.append(
            f"{status} {result['grader']} [{result['label']}] "
            f"expected {result['expected']} actual {result['actual']}"
        )
        if not result["ok"]:
            lines.append(f"  details: {result['details']}")
    counts = _summary(report)
    lines.append(
        f"checked {counts['checked']} fixtures in {report.graders_checked} graders: "
        f"{counts['failed']} failed, {counts['invalid']} invalid"
    )
    return [_ascii(_escape_controls(redact_text(line))) for line in lines]


def render_json(report: Report, code: int) -> str:
    """Return the single JSON object for stdout, with sorted keys and ASCII escapes."""
    # Redact the Python strings before json.dumps escapes them, so a secret after an
    # escaped newline is never cut into a broken JSON escape.
    payload = redact_strings(
        {
            "exit_code": code,
            "errors": list(report.errors),
            "results": report.results,
            "summary": _summary(report),
        }
    )
    return json.dumps(payload, ensure_ascii=True, sort_keys=True) + "\n"


def _write_stderr(text: str) -> None:
    """Write one ASCII diagnostic line to stderr; a missing or closed stderr is skipped."""
    stream = sys.stderr
    if stream is None or stream.closed:
        return
    try:
        stream.write(_ascii(_escape_controls(redact_text(text))) + "\n")
        stream.flush()
    except OSError:
        pass


def _silence_stdout() -> None:
    """Point stdout at the null device so a buffered remainder cannot fail at shutdown."""
    try:
        target_fd = sys.stdout.fileno()
        null_fd = os.open(os.devnull, os.O_WRONLY)
        # When fd 1 was closed, the null device opened onto that same number; it already
        # points at the null device, so closing it would close stdout a second time.
        if null_fd == target_fd:
            return
        try:
            os.dup2(null_fd, target_fd)
        finally:
            os.close(null_fd)
    except (AttributeError, OSError, ValueError):
        pass


def _write_stdout(text: str) -> bool:
    """Write text to stdout and flush it; on any failure, report on stderr and return False."""
    try:
        stream = sys.stdout
        if stream is None or stream.closed:
            raise OSError("stdout is not open")
        stream.write(text)
        stream.flush()
    except OSError as exc:
        _silence_stdout()
        _write_stderr(f"{PROGRAM}: cannot write stdout: {exc}")
        return False
    return True


def emit(report: Report, as_json: bool) -> int:
    """Write the report to stdout and stderr and return the exit code."""
    code = exit_code_for(report)
    for error in report.errors:
        _write_stderr(f"{PROGRAM}: {error}")
    if as_json:
        text = render_json(report, code)
    else:
        text = "".join(line + "\n" for line in render_text(report))
    if not _write_stdout(text):
        return EXIT_INVALID
    return code


def _usage_failure(parser: argparse.ArgumentParser, argv: Sequence[str], message: str) -> int:
    """Report a bad command line: usage and diagnostic on stderr, JSON on stdout if asked."""
    for line in parser.format_usage().splitlines():
        _write_stderr(line)
    _write_stderr(f"{PROGRAM}: error: {message}")
    if "--json" in argv:
        report = Report(errors=[message])
        _write_stdout(render_json(report, EXIT_INVALID))
    return EXIT_INVALID


def main(argv: Sequence[str] | None = None) -> int:
    """Run the self-test validator and return its exit code."""
    args_list = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    try:
        args = parser.parse_args(args_list)
    except _UsageError as exc:
        return _usage_failure(parser, args_list, str(exc))
    return emit(run_selftest(args), args.json)


if __name__ == "__main__":
    install_excepthook()
    sys.exit(main())
