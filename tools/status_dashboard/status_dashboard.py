"""Offline HTML status dashboard generator: inputs, rendering and output."""

import argparse
import collections
import contextlib
import errno
import html
import io
import json
import math
import os
import secrets
import stat
import sys


class InputError(Exception):
    """Raised when the dashboard inputs are invalid."""


class _SingleValueAction(argparse.Action):
    """Accepts an option once; a repeated option is a parse error."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            raise argparse.ArgumentError(self, "given more than once")
        setattr(namespace, self.dest, values)


class _Parser(argparse.ArgumentParser):
    """Argument parser whose error line is printable ASCII on one line."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(
            2,
            "%s: error: %s\n" % (self.prog, _escape_text(message)),
        )


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="status-dashboard",
        allow_abbrev=False,
        description="Write an offline HTML status dashboard.",
    )
    parser.add_argument(
        "--out",
        required=True,
        action=_SingleValueAction,
        metavar="PATH",
        help="HTML file to write (one value)",
    )
    parser.add_argument(
        "--status",
        action=_SingleValueAction,
        metavar="PATH",
        help="status JSON file (one value)",
    )
    parser.add_argument(
        "--eval-report",
        action="append",
        metavar="PATH",
        help="eval report JSON file (repeatable)",
    )
    parser.add_argument(
        "--telemetry",
        action="append",
        metavar="PATH",
        help="telemetry JSON file (repeatable)",
    )
    parser.add_argument(
        "--title",
        action=_SingleValueAction,
        metavar="TEXT",
        help="page title (one value)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print a JSON section summary to stdout after writing",
    )
    parser.color = False
    return parser


def _stderr_ascii(text: str) -> str:
    """Return text with non-ASCII characters as backslash escapes."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


def _escape_text(text: str) -> str:
    """Return text as printable ASCII: other characters become escapes."""
    pieces = []
    for char in text:
        code = ord(char)
        if 32 <= code < 127:
            pieces.append(char)
        elif code < 256:
            pieces.append("\\x%02x" % code)
        elif code < 65536:
            pieces.append("\\u%04x" % code)
        else:
            pieces.append("\\U%08x" % code)
    return "".join(pieces)


def _write_stderr(stderr, text: str) -> None:
    """Write text to stderr; a closed or failing stderr is ignored.

    After a failed write the descriptor points at the null device, so the
    flush at interpreter exit cannot change the exit status.
    """
    if stderr is None or not text:
        return
    try:
        stderr.write(text)
        stderr.flush()
    except (OSError, ValueError):
        _point_at_devnull(stderr)


def _report_error(stderr, message: str) -> None:
    """Write one error line in the tool's standard prefix form."""
    _write_stderr(
        stderr, "status-dashboard: error: %s\n" % _escape_text(message)
    )


def _write_stdout(stdout, stderr, text: str, failure: str) -> int:
    """Write text to stdout and flush; return 0, or 2 after a failure.

    A closed stdout (None) is skipped. A reader that went away is not an
    error (0, quietly). Any other write failure is reported with the
    failure text and gives 2. After a failure the stream's descriptor
    points at the null device, so no later flush fails.
    """
    if stdout is None or not text:
        return 0
    try:
        stdout.write(text)
        stdout.flush()
    except BrokenPipeError:
        _point_at_devnull(stdout)
        return 0
    except (OSError, ValueError):
        _point_at_devnull(stdout)
        _report_error(stderr, failure)
        return 2
    return 0


def _parse_arguments(argv, stdout, stderr):
    """Return (args, None), or (None, exit code) when parsing ends the run."""
    parser = build_parser()
    parser_stdout = io.StringIO()
    parser_stderr = io.StringIO()
    exit_code = None
    args = None
    try:
        with contextlib.redirect_stdout(parser_stdout):
            with contextlib.redirect_stderr(parser_stderr):
                args = parser.parse_args(argv)
    except SystemExit as exit_request:
        exit_code = int(exit_request.code or 0)
    _write_stderr(stderr, _stderr_ascii(parser_stderr.getvalue()))
    write_code = _write_stdout(
        stdout,
        stderr,
        _stderr_ascii(parser_stdout.getvalue()),
        "cannot write the help text to stdout",
    )
    if exit_code is not None:
        return None, exit_code or write_code
    if write_code:
        return None, write_code
    return args, None


def _reject_constant(name):
    raise ValueError("constant %s is not allowed" % name)


def _has_lone_surrogate(value) -> bool:
    """Walk the parsed value with an explicit stack (depth cannot overflow)."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                return True
        elif isinstance(item, dict):
            for key, child in item.items():
                pending.append(key)
                pending.append(child)
        elif isinstance(item, list):
            pending.extend(item)
    return False


def _is_usable_number(value) -> bool:
    """Return True for a number that is finite and converts to a float."""
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _check_numbers(value, where: str) -> None:
    """Reject any number that is not finite or does not fit a float.

    Walks the parsed value with an explicit stack and names the field path
    of the first offender found.
    """
    pending = [(None, value)]
    while pending:
        link, item = pending.pop()
        if isinstance(item, dict):
            children = item.items()
        else:
            children = enumerate(item)
        for key, child in children:
            if isinstance(child, (dict, list)):
                pending.append(((link, key), child))
            elif _is_number(child) and not _is_usable_number(child):
                _type_error(
                    where, _field_path((link, key)), "a finite number"
                )


def _field_path(link) -> str:
    """Return the field path a chain of (parent, key) links stands for."""
    keys = []
    while link is not None:
        link, key = link
        keys.append(key)
    path = ""
    for key in reversed(keys):
        if isinstance(key, int):
            path += "[%d]" % key
        else:
            path += "." + key if path else key
    return path


def load_json_input(path: str, flag: str) -> dict:
    """Read one JSON object input; raise InputError naming flag and path."""
    where = "%s %s" % (flag, ascii(path))
    try:
        mode = os.stat(path).st_mode
    except OSError:
        raise InputError("%s: cannot read file" % where)
    if not stat.S_ISREG(mode):
        raise InputError("%s: not a regular file" % where)
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError:
        raise InputError("%s: cannot read file" % where)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("%s: not valid UTF-8" % where)
    try:
        value = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise InputError("%s: not valid JSON" % where)
    if not isinstance(value, dict):
        raise InputError("%s: top-level JSON value must be an object" % where)
    if _has_lone_surrogate(value):
        raise InputError("%s: contains a lone surrogate" % where)
    _check_numbers(value, where)
    if flag == "--eval-report":
        _check_eval_report(value, where)
    if flag == "--status":
        _check_status(value, where)
    if flag == "--telemetry":
        _check_telemetry(value, where)
    return value


def _check_eval_report(value: dict, where: str) -> None:
    """Require summary.by_harness or cases in an eval report object."""
    summary = value.get("summary")
    has_by_harness = isinstance(summary, dict) and "by_harness" in summary
    if not has_by_harness and "cases" not in value:
        raise InputError(
            "%s: eval report needs summary.by_harness or cases" % where
        )
    _check_eval_fields(value, where)


_EVAL_COUNT_FIELDS = ("runs", "scored_runs", "unscored_runs", "passed_runs")
_EVAL_NUMBER_FIELDS = ("pass_rate", "mean_score", "ablation_delta")


def _is_str(value) -> bool:
    return isinstance(value, str)


def _is_bool(value) -> bool:
    return isinstance(value, bool)


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


_MAX_RATE_MAGNITUDE = 1e300
_BOUNDED_NUMBER = "a number no larger than 1e300 in absolute value"


def _is_bounded_number(value) -> bool:
    """Return True for a number whose size cannot overflow when rendered."""
    return _is_number(value) and abs(value) <= _MAX_RATE_MAGNITUDE


def _is_string_list(value) -> bool:
    return isinstance(value, list) and all(
        isinstance(item, str) for item in value
    )


def _is_str_or_string_list(value) -> bool:
    return _is_str(value) or _is_string_list(value)


def _is_str_or_int(value) -> bool:
    return _is_str(value) or _is_int(value)


def _check_value(where, field, value, valid, expected) -> None:
    """Raise InputError unless value is null (missing) or valid."""
    if value is not None and not valid(value):
        _type_error(where, field, expected)


def _mapping(value, field: str, where: str, optional: bool = False) -> dict:
    """Return value as a mapping; null is an empty mapping when optional.

    A null where the contract needs a mapping is an input error.
    """
    if value is None and optional:
        return {}
    if not isinstance(value, dict):
        _type_error(where, field, "a mapping")
    return value


def _check_stats(entry, path: str, where: str) -> None:
    """Check one by_harness entry or case arm, field by field."""
    stats = _mapping(entry, path, where)
    for key in _EVAL_COUNT_FIELDS:
        _check_value(
            where, "%s.%s" % (path, key), stats.get(key), _is_int, "an integer"
        )
    for key in _EVAL_NUMBER_FIELDS:
        _check_value(
            where,
            "%s.%s" % (path, key),
            stats.get(key),
            _is_bounded_number,
            _BOUNDED_NUMBER,
        )


def _check_case(case: str, harnesses, where: str) -> None:
    """Check cases.<case>: a mapping of harness mappings of arm mappings."""
    path = "cases.%s" % case
    for harness, entry in _mapping(harnesses, path, where).items():
        entry_path = "%s.%s" % (path, harness)
        arms = _mapping(entry, entry_path, where)
        _check_value(
            where,
            entry_path + ".ablation_delta",
            arms.get("ablation_delta"),
            _is_bounded_number,
            _BOUNDED_NUMBER,
        )
        for arm, stats in arms.items():
            if arm != "ablation_delta":
                _check_stats(stats, "%s.%s" % (entry_path, arm), where)


def _check_eval_fields(report: dict, where: str) -> None:
    """Check the field types of an eval report (null means missing)."""
    _check_value(
        where, "timestamp", report.get("timestamp"), _is_str, "a string"
    )
    _check_value(
        where, "threshold", report.get("threshold"), _is_number, "a number"
    )
    _check_value(
        where,
        "meets_threshold",
        report.get("meets_threshold"),
        _is_bool,
        "a boolean",
    )
    _check_value(
        where, "total_runs", report.get("total_runs"), _is_int, "an integer"
    )
    _check_value(
        where,
        "skipped_cases",
        report.get("skipped_cases"),
        _is_string_list,
        "a list of strings",
    )
    summary = _mapping(report.get("summary"), "summary", where, True)
    by_harness = _mapping(
        summary.get("by_harness"), "summary.by_harness", where, True
    )
    for name, entry in by_harness.items():
        _check_stats(entry, "summary.by_harness.%s" % name, where)
    cases = _mapping(report.get("cases"), "cases", where, True)
    for case, harnesses in cases.items():
        _check_case(case, harnesses, where)


_STATUS_TEXT_FIELDS = ("page_title", "as_of", "working", "needs_you")
_STATUS_LIST_FIELDS = (
    "ready_to_merge",
    "open_questions",
    "waiting_on_runners",
)


def _type_error(where: str, field: str, expected: str) -> None:
    raise InputError(
        "%s: field %s must be %s" % (where, _escape_text(field), expected)
    )


_READY_STR_FIELDS = (
    "pr_url",
    "summary",
    "repo",
    "story",
    "verification",
    "harness",
)
_QUESTION_STR_FIELDS = (
    "story",
    "topic",
    "question",
    "recommendation",
    "status",
    "harness",
    "class",
    "why_not_settled",
    "context_text",
    "context_url",
    "context_link_label",
)


def _check_str_fields(record: dict, path: str, names, where: str) -> None:
    """Require each named field of record to be a string (null is missing)."""
    for name in names:
        _check_value(
            where,
            "%s.%s" % (path, name),
            record.get(name),
            _is_str,
            "a string",
        )


def _check_ready_item(item: dict, path: str, where: str) -> None:
    _check_str_fields(item, path, _READY_STR_FIELDS, where)
    _check_pr_number(item.get("pr_number"), path + ".pr_number", where)


def _check_question(item: dict, path: str, where: str) -> None:
    _check_str_fields(item, path, _QUESTION_STR_FIELDS, where)
    _check_value(
        where,
        path + ".id",
        item.get("id"),
        _is_str_or_int,
        "an integer or a string",
    )
    _check_options(item.get("options"), path + ".options", where)


def _check_runner(entry, path: str, where: str) -> None:
    if isinstance(entry, dict):
        _check_str_fields(entry, path, ("text", "harness"), where)


_STATUS_ENTRY_CHECKS = (
    ("ready_to_merge", _check_ready_item),
    ("open_questions", _check_question),
    ("waiting_on_runners", _check_runner),
)


def _check_status(status: dict, where: str) -> None:
    """Check the field types of a status object; raise InputError."""
    for field in _STATUS_TEXT_FIELDS:
        _check_value(where, field, status.get(field), _is_str, "a string")
    for field in _STATUS_LIST_FIELDS:
        _check_status_list(status.get(field), field, where)
    for field, check in _STATUS_ENTRY_CHECKS:
        for index, entry in enumerate(status.get(field) or ()):
            check(entry, "%s[%d]" % (field, index), where)


def _check_status_list(value, field: str, where: str) -> None:
    """Require a list of mappings (waiting_on_runners also takes strings)."""
    if value is None:
        return
    if not isinstance(value, list):
        _type_error(where, field, "a list")
    if field == "waiting_on_runners":
        allowed, expected = (dict, str), "a list of strings or objects"
    else:
        allowed, expected = (dict,), "a list of objects"
    for entry in value:
        if not isinstance(entry, allowed):
            _type_error(where, field, expected)


def _check_options(options, field: str, where: str) -> None:
    """Require options to be a string or a list of strings."""
    _check_value(
        where,
        field,
        options,
        _is_str_or_string_list,
        "a list of strings or a string",
    )


def _check_pr_number(value, field: str, where: str) -> None:
    """Require pr_number to be an integer or a string (bool is rejected)."""
    _check_value(where, field, value, _is_str_or_int, "an integer or a string")


_SESSION_STR_FIELDS = ("session_id", "harness")
_SESSION_INT_FIELDS = (
    "event_count",
    "compaction",
    "restart",
    "gate_denied",
    "gate_allowed",
    "skill_load",
    "tool_error",
    "quota_exhausted",
)
_SESSION_NUMBER_FIELDS = (
    "span_seconds",
    "early_gate_denial_rate",
    "late_gate_denial_rate",
    "drift_delta",
)
_SESSION_RULES = (
    (_SESSION_STR_FIELDS, _is_str, "a string"),
    (_SESSION_INT_FIELDS, _is_int, "an integer"),
    (_SESSION_NUMBER_FIELDS, _is_number, "a number"),
)
_SKILL_RULES = ((("invalid_evidence_claims",), _is_int, "an integer"),)
_VERIFIED_SCALARS = ("helped", "hurt", "neutral")
_VERIFIED_RULES = (
    (_VERIFIED_SCALARS, _is_int, "an integer"),
    (("evidence_ids",), _is_string_list, "a list of strings"),
)
_SUBJECTIVE_SCALARS = ("count",)
_SUBJECTIVE_RULES = ((_SUBJECTIVE_SCALARS, _is_int, "an integer"),)
_SKILL_COUNT_MAPS = ("restriction_counts", "friction_kind_counts")


def _check_fields(record: dict, path: str, where: str, rules) -> None:
    """Check each named field of record against its (valid, expected) rule."""
    for names, valid, expected in rules:
        for name in names:
            _check_value(
                where,
                "%s.%s" % (path, name),
                record.get(name),
                valid,
                expected,
            )


def _check_int_map(value, path: str, where: str) -> None:
    """Check a count map: a mapping of integers (null values are missing)."""
    for key, count in _mapping(value, path, where, True).items():
        _check_value(
            where, "%s.%s" % (path, key), count, _is_int, "an integer"
        )


def _check_session(session, path: str, where: str) -> None:
    """Check one session row: scalar types and the tier count map."""
    record = _mapping(session, path, where)
    _check_fields(record, path, where, _SESSION_RULES)
    _check_int_map(
        record.get("quota_exhausted_by_tier"),
        path + ".quota_exhausted_by_tier",
        where,
    )


def _check_sessions(value, where: str) -> None:
    """Check the sessions list: a list of session rows (null is missing)."""
    if value is None:
        return
    if not isinstance(value, list):
        _type_error(where, "sessions", "a list")
    for index, session in enumerate(value):
        _check_session(session, "sessions[%d]" % index, where)


def _check_block(block, path: str, where: str, rules) -> None:
    """Check one verified or subjective block: scalars and count maps."""
    record = _mapping(block, path, where, True)
    _check_fields(record, path, where, rules)
    for name in _SKILL_COUNT_MAPS:
        _check_int_map(record.get(name), "%s.%s" % (path, name), where)


def _check_skill(skill, path: str, where: str) -> None:
    """Check one skill entry: its claim count and both blocks."""
    record = _mapping(skill, path, where)
    _check_fields(record, path, where, _SKILL_RULES)
    _check_block(
        record.get("verified"), path + ".verified", where, _VERIFIED_RULES
    )
    _check_block(
        record.get("subjective"),
        path + ".subjective",
        where,
        _SUBJECTIVE_RULES,
    )


def _check_telemetry(report: dict, where: str) -> None:
    """Check the field types of a telemetry object (null means missing)."""
    _check_sessions(report.get("sessions"), where)
    skills = _mapping(report.get("skills"), "skills", where, True)
    for name, skill in skills.items():
        _check_skill(skill, "skills.%s" % name, where)


def _load_inputs(args):
    """Load every provided input in order; the first bad input raises.

    Return (status, eval_reports, telemetry_reports): the status object or
    None, then the loaded eval reports and telemetry reports as lists.
    """
    status = None
    if args.status is not None:
        status = load_json_input(args.status, "--status")
    eval_reports = []
    for path in args.eval_report or ():
        eval_reports.append(load_json_input(path, "--eval-report"))
    telemetry_reports = []
    for path in args.telemetry or ():
        telemetry_reports.append(load_json_input(path, "--telemetry"))
    return status, eval_reports, telemetry_reports


def _is_same_file(out_info, path: str) -> bool:
    """Return True when path names the file that out_info describes."""
    try:
        info = os.stat(path)
    except OSError:
        return False
    return info.st_dev == out_info.st_dev and info.st_ino == out_info.st_ino


def _unresolved_before_dotdot(out: str):
    """Return the OSError for a ".." that follows an unresolvable part.

    Resolving such a path by name alone would drop that part and the "..",
    so the file written would not be the one named. Return None when every
    part that a ".." follows can be looked up.
    """
    parts = out.split("/")
    for index, part in enumerate(parts):
        if part != "..":
            continue
        try:
            os.stat("/".join(parts[: index + 1]) or "/")
        except OSError as error:
            return error
    return None


def _dotdot_refusal(out: str, error: OSError) -> str:
    """Return the message that names why a ".." in out cannot be resolved."""
    if error.errno == errno.ELOOP:
        return "--out %s: symbolic link loop" % ascii(out)
    if error.errno in (errno.ENOENT, errno.ENOTDIR):
        return "--out %s: a missing folder is followed by .." % ascii(out)
    return "--out %s: a folder that cannot be read is followed by .." % (
        ascii(out)
    )


def check_out_target(out: str, inputs) -> None:
    """Raise InputError when out is not a regular file or is an input.

    The checks run on the resolved path, the one the write replaces. Only
    stat is used, so a named pipe or device at out is never opened. A path
    that does not exist yet is accepted; the write step reports its errors.
    A symbolic link loop at out is refused, since the write would replace
    the link. A final part of "." or "..", and a ".." after a part that
    cannot be looked up (a loop, a missing or unreadable folder), are
    refused.
    """
    if os.path.basename(out) in (".", ".."):
        raise InputError("--out %s: names a folder" % ascii(out))
    unresolved = _unresolved_before_dotdot(out)
    if unresolved is not None:
        raise InputError(_dotdot_refusal(out, unresolved))
    try:
        out_info = os.stat(os.path.realpath(out))
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise InputError("--out %s: symbolic link loop" % ascii(out))
        return
    if not stat.S_ISREG(out_info.st_mode):
        raise InputError("--out is not a regular file: %s" % ascii(out))
    for path in inputs:
        if _is_same_file(out_info, path):
            raise InputError(
                "--out is the same file as input %s" % ascii(path)
            )


def _input_paths(args) -> list:
    """Return every input path named on the command line, in order."""
    paths = [] if args.status is None else [args.status]
    return paths + list(args.eval_report or ()) + list(args.telemetry or ())


def esc(value) -> str:
    """Return the HTML-escaped form of value; None becomes an empty string."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


_SAFE_SCHEMES = ("https://", "http://")


def safe_link(url) -> str | None:
    """Return the stripped url if it is http(s) or a fragment, else None."""
    if not isinstance(url, str):
        return None
    link = url.strip()
    lowered = link.lower()
    for scheme in _SAFE_SCHEMES:
        if lowered.startswith(scheme) and len(link) > len(scheme):
            return link
    if link.startswith("#"):
        return link
    return None


def to_ascii(text: str) -> str:
    """Return text with every non-ASCII character as a numeric entity."""
    return text.encode("ascii", "xmlcharrefreplace").decode("ascii")


def _line(html_text: str) -> str:
    """Return html_text as a paragraph, or an empty string when it is empty."""
    return "<p>%s</p>" % html_text if html_text else ""


def _field(label: str, html_value: str) -> str:
    """Return a labelled paragraph; an empty value leaves the row out."""
    if not html_value:
        return ""
    return _line("%s: %s" % (esc(label), html_value))


def _card(parts) -> str:
    return '<div class="card">%s</div>' % "".join(parts)


def _section(heading: str, content: str) -> str:
    """Return an h2 heading and its content; nothing when content is empty."""
    return "<h2>%s</h2>%s" % (esc(heading), content) if content else ""


def _link(url, label=None) -> str:
    """Return an anchor for a safe URL, else label and URL as plain text."""
    link = safe_link(url)
    if link is None:
        return " - ".join(esc(part) for part in (label, url) if part)
    return '<a href="%s" rel="noopener noreferrer">%s</a>' % (
        esc(link),
        esc(label or link),
    )


def _meta(as_of) -> str:
    """Return the as-of paragraph; nothing when as_of is missing or empty."""
    if not esc(as_of):
        return ""
    return _meta_paragraph("As of " + str(as_of))


def _ready_card(item: dict) -> str:
    number = esc(item.get("pr_number"))
    return _card(
        [
            _line("PR #" + number) if number else "",
            _line(_link(item.get("pr_url"))),
            _line(esc(item.get("summary"))),
            _field("Repo", esc(item.get("repo"))),
            _field("Story", esc(item.get("story"))),
            _field("Verification", esc(item.get("verification"))),
            _field("Harness", esc(item.get("harness"))),
        ]
    )


_QUESTION_FIELDS = (
    ("ID", "id"),
    ("Story", "story"),
    ("Topic", "topic"),
    ("Question", "question"),
)
_QUESTION_DETAILS = (
    ("Recommendation", "recommendation"),
    ("Status", "status"),
    ("Harness", "harness"),
    ("Class", "class"),
    ("Why not settled", "why_not_settled"),
    ("Context", "context_text"),
)


def _options(options) -> str:
    """Return options as a list; a single string is one item."""
    items = [options] if isinstance(options, str) else options or []
    lis = "".join("<li>%s</li>" % esc(option) for option in items if option)
    return "<ul>%s</ul>" % lis if lis else ""


def _question_card(item: dict) -> str:
    parts = [
        _field(label, esc(item.get(key))) for label, key in _QUESTION_FIELDS
    ]
    parts.append(_options(item.get("options")))
    parts.extend(
        _field(label, esc(item.get(key))) for label, key in _QUESTION_DETAILS
    )
    parts.append(
        _field(
            "Context link",
            _link(item.get("context_url"), item.get("context_link_label")),
        )
    )
    return _card(parts)


def _waiting_item(entry) -> str:
    if isinstance(entry, str):
        return "<li>%s</li>" % esc(entry)
    harness = esc(entry.get("harness"))
    suffix = " (%s)" % harness if harness else ""
    return "<li>%s%s</li>" % (esc(entry.get("text")), suffix)


def _waiting_list(entries) -> str:
    items = "".join(_waiting_item(entry) for entry in entries)
    return "<ul>%s</ul>" % items if items else ""


def _ready_section(items) -> str:
    cards = "".join(_ready_card(item) for item in items)
    return _section("Ready to merge", cards)


def _questions_section(items) -> str:
    cards = "".join(_question_card(item) for item in items)
    return _section("Open questions", cards)


def _waiting_section(entries) -> str:
    return _section("Waiting on runners", _waiting_list(entries))


def render_status(status: dict) -> str:
    """Return the HTML body fragment for the status panel (all escaped)."""
    text = "".join(
        (
            _meta(status.get("as_of")),
            _section("Working", _line(esc(status.get("working")))),
            _section("Needs you", _line(esc(status.get("needs_you")))),
            _ready_section(status.get("ready_to_merge") or ()),
            _questions_section(status.get("open_questions") or ()),
            _waiting_section(status.get("waiting_on_runners") or ()),
        )
    )
    if not text:
        return "<h2>Status</h2>" + _meta_paragraph("No status items.")
    return text


def _status_items(status: dict) -> int:
    """Return the status item count: ready, question and runner entries."""
    return sum(
        len(status.get(key) or ())
        for key in ("ready_to_merge", "open_questions", "waiting_on_runners")
    )


def _argument_text(text: str) -> str:
    """Return a command-line text as UTF-8 text, whatever the locale was.

    Bytes the interpreter could not decode come back as the original bytes,
    read as UTF-8; invalid sequences become U+FFFD. Text that holds real
    non-ASCII characters is returned unchanged.
    """
    try:
        raw = os.fsencode(text)
    except UnicodeEncodeError:
        return text
    return raw.decode("utf-8", "replace")


def unique_stems(paths) -> list:
    """Return one label stem per path: repeats get " #2", " #3", ..."""
    used = set()
    stems = []
    for path in paths:
        base = _argument_text(os.path.splitext(os.path.basename(path))[0])
        label, count = base, 1
        while label in used:
            count += 1
            label = "%s #%d" % (base, count)
        used.add(label)
        stems.append(label)
    return stems


def _by_harness_of(report: dict) -> dict:
    """Return a report's summary.by_harness mapping; absent means empty."""
    return (report.get("summary") or {}).get("by_harness") or {}


def _cases_of(report: dict) -> dict:
    """Return a report's cases mapping; absent means empty."""
    return report.get("cases") or {}


def _report_harnesses(report: dict) -> set:
    """Return the harness names a report mentions in its summary or cases."""
    names = set(_by_harness_of(report))
    for harnesses in _cases_of(report).values():
        names.update(harnesses)
    return names


def _harness_counts(reports) -> collections.Counter:
    """Count in how many reports each harness name appears."""
    counts = collections.Counter()
    for _stem, report in reports:
        counts.update(_report_harnesses(report))
    return counts


def _label(counts, stem: str, harness: str) -> str:
    """Return the harness label: bare name unless several reports share it."""
    if counts[harness] > 1:
        return "%s (%s)" % (harness, stem)
    return harness


def _row(cells, tag: str = "td") -> str:
    """Return one table row; every cell is escaped and uses tag."""
    return "<tr>%s</tr>" % "".join(
        "<%s>%s</%s>" % (tag, esc(cell), tag) for cell in cells
    )


def _table(headers, rows) -> str:
    body = "".join(_row(cells) for cells in rows)
    return '<div class="table-wrap"><table>%s%s</table></div>' % (
        _row(headers, "th"),
        body,
    )


def _count_or_zero(stats: dict, key: str) -> int:
    return stats.get(key) or 0


def _format_rate(rate) -> str:
    return "UNSCORED" if rate is None else "%.0f%%" % (float(rate) * 100)


def _format_score(score) -> str:
    return "UNSCORED" if score is None else "%.2f" % score


def _format_delta(delta) -> str:
    return "n/a" if delta is None else "%+.2f" % delta


def _format_arm(arm) -> str:
    """Return "PASS% (passed/scored, mean)", UNSCORED, or "-" when absent."""
    if arm is None:
        return "-"
    scored = _count_or_zero(arm, "scored_runs")
    rate, mean = arm.get("pass_rate"), arm.get("mean_score")
    if not scored or rate is None or mean is None:
        return "UNSCORED"
    return "%s (%d/%d, %.2f)" % (
        _format_rate(rate),
        _count_or_zero(arm, "passed_runs"),
        scored,
        mean,
    )


_SUMMARY_HEADERS = (
    "Harness",
    "Runs",
    "Scored",
    "Unscored",
    "Passed",
    "Pass rate",
    "Mean score",
    "Ablation delta",
)


def _summary_cells(label: str, stats: dict) -> list:
    """Return one summary row: the label, the counts, then the rates."""
    return (
        [label]
        + [str(_count_or_zero(stats, key)) for key in _EVAL_COUNT_FIELDS]
        + [
            _format_rate(stats.get("pass_rate")),
            _format_score(stats.get("mean_score")),
            _format_delta(stats.get("ablation_delta")),
        ]
    )


def _summary_rows(reports, counts) -> list:
    """Return one summary row per (report, harness), sorted by label."""
    rows = []
    for stem, report in reports:
        for harness, stats in _by_harness_of(report).items():
            label = _label(counts, stem, harness)
            rows.append(_summary_cells(label, stats))
    rows.sort(key=lambda cells: cells[0])
    return rows


def _summary_table(rows) -> str:
    """Return the summary table, or nothing when no report has by_harness."""
    if not rows:
        return ""
    return _table(_SUMMARY_HEADERS, rows)


_ARM_ORDER = ("with", "without")


def _arm_names(reports) -> list:
    """Return arm names: "with" and "without" first, then the rest sorted."""
    names = set()
    for _stem, report in reports:
        for harnesses in _cases_of(report).values():
            for entry in harnesses.values():
                names.update(arm for arm in entry if arm != "ablation_delta")
    preferred = [arm for arm in _ARM_ORDER if arm in names]
    return preferred + sorted(names - set(preferred))


def _case_rows(reports, counts, arms) -> list:
    """Return case rows: case sorted, then report order, then harness."""
    names = {case for _stem, report in reports for case in _cases_of(report)}
    rows = []
    for case in sorted(names):
        for stem, report in reports:
            cases = _cases_of(report)
            for harness in sorted(cases.get(case) or {}):
                entry = cases[case][harness]
                cells = [case, _label(counts, stem, harness)]
                cells += [_format_arm(entry.get(arm)) for arm in arms]
                cells.append(_format_delta(entry.get("ablation_delta")))
                rows.append(cells)
    return rows


def _cases_table(reports, counts) -> str:
    """Return the cases table under its heading, or nothing without cases."""
    if not any(report.get("cases") for _stem, report in reports):
        return ""
    arms = _arm_names(reports)
    headers = ["Case", "Harness"] + arms + ["Ablation delta"]
    return "<h3>Cases</h3>" + _table(
        headers, _case_rows(reports, counts, arms)
    )


def _meta_paragraph(text: str) -> str:
    """Return text, escaped, as a meta paragraph for eval and telemetry."""
    return '<p class="meta">%s</p>' % esc(text)


def _meta_line(stem: str, report: dict) -> str:
    """Return the meta paragraph for one report; absent fields are skipped."""
    parts = []
    if report.get("timestamp") is not None:
        parts.append("timestamp %s" % report["timestamp"])
    if report.get("threshold") is not None:
        parts.append("threshold %.2f" % report["threshold"])
    if report.get("meets_threshold") is not None:
        verdict = "yes" if report["meets_threshold"] else "no"
        parts.append("meets threshold %s" % verdict)
    if report.get("total_runs") is not None:
        parts.append("total runs %d" % report["total_runs"])
    if report.get("skipped_cases") is not None:
        skipped = ", ".join(report["skipped_cases"]) or "none"
        parts.append("skipped cases %s" % skipped)
    text = stem + (": " + "; ".join(parts) if parts else "")
    return _meta_paragraph(text)


def _eval_panel(reports) -> tuple:
    """Return the eval panel fragment and its item count (summary rows)."""
    counts = _harness_counts(reports)
    rows = _summary_rows(reports, counts)
    parts = ["<h2>Eval pass rates</h2>"]
    parts += [_meta_line(stem, report) for stem, report in reports]
    parts.append(_summary_table(rows))
    parts.append(_cases_table(reports, counts))
    return "".join(parts), len(rows)


def _new_skill_total() -> dict:
    """Return an empty per-skill total: verified, subjective and claims."""
    return {"verified": {}, "subjective": {}, "invalid_evidence_claims": 0}


def _add_counts(total: dict, block: dict, scalars) -> None:
    """Sum the named scalar counts and the count maps of block into total."""
    for name in scalars:
        total[name] = total.get(name, 0) + _count_or_zero(block, name)
    for name in _SKILL_COUNT_MAPS:
        counts = total.setdefault(name, collections.Counter())
        for key, count in (block.get(name) or {}).items():
            if count is not None:
                counts[key] += count


def _merge_skill(total: dict, skill: dict) -> None:
    """Add one file's skill entry into the running per-skill total."""
    verified = skill.get("verified") or {}
    _add_counts(total["verified"], verified, _VERIFIED_SCALARS)
    subjective = skill.get("subjective") or {}
    _add_counts(total["subjective"], subjective, _SUBJECTIVE_SCALARS)
    ids = total["verified"].setdefault("evidence_ids", set())
    ids.update(verified.get("evidence_ids") or ())
    total["invalid_evidence_claims"] += _count_or_zero(
        skill, "invalid_evidence_claims"
    )


def merge_telemetry(files) -> dict:
    """Merge (source, report) pairs into session rows and per-skill totals.

    Rows are a list, so equal session ids from different sources never
    overwrite each other; they are sorted by (source, session_id as text).
    Returns the per-file (source, sessions, skills) sizes in argument order,
    the rows and the skill totals keyed by skill name.
    """
    sizes, rows, skills = [], [], {}
    for source, report in files:
        sessions = report.get("sessions") or []
        file_skills = report.get("skills") or {}
        sizes.append((source, len(sessions), len(file_skills)))
        rows.extend((source, session or {}) for session in sessions)
        for name, skill in file_skills.items():
            total = skills.setdefault(name, _new_skill_total())
            _merge_skill(total, skill or {})
    rows.sort(key=lambda row: (row[0], str(row[1].get("session_id") or "")))
    return {"files": sizes, "sessions": rows, "skills": skills}


_SESSION_HEADERS = (
    "Source",
    "Session",
    "Harness",
    "Events",
    "Span (s)",
    "Compaction",
    "Restart",
    "Gate denied",
    "Gate allowed",
    "Skill load",
    "Tool error",
    "Quota exhausted",
    "Quota by tier",
    "Early denial rate",
    "Late denial rate",
    "Drift delta",
)
_VERIFIED_HEADERS = (
    "Skill",
    "Helped",
    "Hurt",
    "Neutral",
    "Restrictions",
    "Friction kinds",
    "Evidence ids",
    "Invalid evidence claims",
)
_SUBJECTIVE_HEADERS = ("Skill", "Count", "Restrictions", "Friction kinds")


def _text_or_dash(value) -> str:
    return "-" if value is None else str(value)


def _format_number(value, fmt: str) -> str:
    return "-" if value is None else fmt % value


def _format_counts(counts) -> str:
    """Return "kind=n, kind2=m" sorted by kind, or "-" when there are none."""
    items = sorted(
        (key, count)
        for key, count in (counts or {}).items()
        if count is not None
    )
    return ", ".join("%s=%d" % item for item in items) or "-"


def _session_cells(source: str, session: dict) -> list:
    """Return one session row, cells in the order of _SESSION_HEADERS."""
    return [
        source,
        _text_or_dash(session.get("session_id")),
        _text_or_dash(session.get("harness")),
        str(_count_or_zero(session, "event_count")),
        _format_number(session.get("span_seconds"), "%.1f"),
        str(_count_or_zero(session, "compaction")),
        str(_count_or_zero(session, "restart")),
        str(_count_or_zero(session, "gate_denied")),
        str(_count_or_zero(session, "gate_allowed")),
        str(_count_or_zero(session, "skill_load")),
        str(_count_or_zero(session, "tool_error")),
        str(_count_or_zero(session, "quota_exhausted")),
        _format_counts(session.get("quota_exhausted_by_tier")),
        _format_number(session.get("early_gate_denial_rate"), "%.2f"),
        _format_number(session.get("late_gate_denial_rate"), "%.2f"),
        _format_number(session.get("drift_delta"), "%+.2f"),
    ]


def _verified_cells(name: str, total: dict) -> list:
    verified = total["verified"]
    return [
        name,
        str(_count_or_zero(verified, "helped")),
        str(_count_or_zero(verified, "hurt")),
        str(_count_or_zero(verified, "neutral")),
        _format_counts(verified.get("restriction_counts")),
        _format_counts(verified.get("friction_kind_counts")),
        ", ".join(sorted(verified.get("evidence_ids") or ())) or "-",
        str(total["invalid_evidence_claims"]),
    ]


def _subjective_cells(name: str, total: dict) -> list:
    subjective = total["subjective"]
    return [
        name,
        str(_count_or_zero(subjective, "count")),
        _format_counts(subjective.get("restriction_counts")),
        _format_counts(subjective.get("friction_kind_counts")),
    ]


def _meta_lines(files) -> str:
    """Return one meta paragraph per file: SOURCE, sessions, skills."""
    return "".join(
        _meta_paragraph("%s: %d sessions, %d skills" % item) for item in files
    )


def _sessions_section(rows) -> str:
    if not rows:
        return ""
    cells = [_session_cells(source, session) for source, session in rows]
    return "<h3>Sessions</h3>" + _table(_SESSION_HEADERS, cells)


def _skills_section(heading: str, headers, skills, cells_of) -> str:
    """Return one skills table under its heading; nothing without skills."""
    if not skills:
        return ""
    rows = [cells_of(name, skills[name]) for name in sorted(skills)]
    return "<h3>%s</h3>%s" % (heading, _table(headers, rows))


def render_telemetry(merged: dict) -> str:
    """Return the telemetry panel fragment for a merge_telemetry result."""
    return "".join(
        (
            "<h2>Friction telemetry</h2>",
            _meta_lines(merged["files"]),
            _sessions_section(merged["sessions"]),
            _skills_section(
                "Skills (verified)",
                _VERIFIED_HEADERS,
                merged["skills"],
                _verified_cells,
            ),
            _skills_section(
                "Skills (subjective)",
                _SUBJECTIVE_HEADERS,
                merged["skills"],
                _subjective_cells,
            ),
        )
    )


def _telemetry_panel(pairs) -> tuple:
    """Return the telemetry panel fragment and its item count (rows)."""
    merged = merge_telemetry(pairs)
    return render_telemetry(merged), len(merged["sessions"])


def render_panels(status, eval_pairs, telemetry_pairs) -> tuple:
    """Return (body, sections) for status, then eval, then telemetry panels.

    body is the HTML fragment; sections maps each panel rendered to its
    item count, computed by the same builder that renders the panel.
    """
    parts, sections = [], {}
    if status is not None:
        parts.append(render_status(status))
        sections["status"] = _status_items(status)
    if eval_pairs:
        html_text, sections["eval"] = _eval_panel(eval_pairs)
        parts.append(html_text)
    if telemetry_pairs:
        html_text, sections["telemetry"] = _telemetry_panel(telemetry_pairs)
        parts.append(html_text)
    return "".join(parts), sections


DEFAULT_TITLE = "Story-to-Ship Status Dashboard"

_PAGE_STYLE = """\
:root {
  color-scheme: light;
  --bg: #f6f7f9;
  --surface: #ffffff;
  --fg: #1c2330;
  --muted: #5a6577;
  --line: #dde2ea;
  --accent: #1f6f8b;
  --font-body: system-ui, -apple-system, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, "SFMono-Regular", Menlo, monospace;
}
@media (prefers-color-scheme: light) {
  :root { color-scheme: light; }
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --bg: #12161d; --surface: #1a2029; --fg: #e4e8ef; --muted: #9aa5b6;
    --line: #2c3442; --accent: #6fbfd8;
  }
}
body {
  margin: 0;
  background: var(--bg);
  color: var(--fg);
  font: 15px/1.55 var(--font-body);
}
main {
  max-width: 44rem;
  margin: 0 auto;
  padding: 24px 16px 48px;
  display: grid;
  gap: 16px;
}
h1 { font-size: 1.6rem; font-weight: 600; margin: 0; text-wrap: balance; }
a { color: var(--accent); }
a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
code, pre { font-family: var(--font-mono); }
.table-wrap { overflow-x: auto; }
h2 { font-size: 1.1rem; font-weight: 600; margin: 12px 0 0; }
.meta { color: var(--muted); font-size: 0.9rem; margin: 0; }
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 12px 14px;
}
.card p { margin: 4px 0; overflow-wrap: anywhere; }
.card li { overflow-wrap: anywhere; }
table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
th, td {
  border-bottom: 1px solid var(--line);
  padding: 4px 8px;
  text-align: left;
  vertical-align: top;
}
th { color: var(--muted); font-weight: 600; }
"""


def render_page(title: str, body: str) -> str:
    """Return the complete ASCII page; escape the title, not the body."""
    text = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport"'
        ' content="width=device-width, initial-scale=1">\n'
        "<title>%s</title>\n"
        "<style>\n%s</style>\n"
        "</head>\n"
        "<body><main><h1>%s</h1>%s</main></body>\n"
        "</html>\n"
    ) % (esc(title), _PAGE_STYLE, esc(title), body)
    return to_ascii(text)


def _write_temp_file(tmp_path: str, text: str) -> None:
    """Create tmp_path exclusively, write text as ASCII and flush it to disk."""
    fd = os.open(tmp_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
    with os.fdopen(fd, "wb") as handle:
        handle.write(text.encode("ascii"))
        handle.flush()
        os.fsync(handle.fileno())


def _remove_quietly(tmp_path: str) -> None:
    """Remove tmp_path, ignoring a file that is already gone."""
    try:
        os.unlink(tmp_path)
    except FileNotFoundError:
        pass


def write_output(path: str, text: str) -> None:
    """Write text as ASCII to path, replacing it atomically.

    A symlink at path is resolved first, so its target is replaced and the
    link stays in place. Missing parent folders are created. The text goes
    to a temporary file in the target's folder, which then replaces the
    target; on any failure the temporary file is removed and the target is
    left unchanged. Raise OSError for a path that names a folder (ends with
    a separator).
    """
    if os.path.basename(path) in ("", ".", ".."):
        raise IsADirectoryError(
            errno.EISDIR, "output path names a folder", path
        )
    target = os.path.realpath(path)
    folder = os.path.dirname(target)
    os.makedirs(folder, exist_ok=True)
    tmp_path = os.path.join(
        folder, ".status-dashboard-%s.tmp" % secrets.token_hex(8)
    )
    try:
        _write_temp_file(tmp_path, text)
        os.replace(tmp_path, target)
    except BaseException:
        _remove_quietly(tmp_path)
        raise


def _status_title(status) -> str:
    """Return the status object's non-empty page_title, else the default."""
    if status is not None:
        page_title = status.get("page_title")
        if isinstance(page_title, str) and page_title:
            return page_title
    return DEFAULT_TITLE


def _labeled(paths, reports) -> list:
    """Return (label stem, report) pairs for the loaded reports of paths."""
    return list(zip(unique_stems(paths or ()), reports))


def summarize(title: str, sections: dict) -> str:
    """Return the --json summary; sections maps each name to its item count."""
    return json.dumps(
        {
            "title": title,
            "sections": {
                name: {"items": count} for name, count in sections.items()
            },
        },
        ensure_ascii=True,
        sort_keys=True,
    )


def _point_at_devnull(stream) -> None:
    """Send the stream's descriptor to the null device; no later flush fails."""
    try:
        target = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(devnull, target)
        finally:
            if devnull != target:
                os.close(devnull)
    except OSError:
        pass


def _write_summary(stdout, stderr, text: str) -> int:
    """Write the --json summary line; return the exit code.

    A reader that went away is not an error (exit 0, quietly). Any other
    write failure, or a closed stdout, is reported and exits 2. The HTML
    file is already written by then and stays.
    """
    if stdout is None:
        _report_error(stderr, "--json: standard output is closed")
        return 2
    return _write_stdout(
        stdout,
        stderr,
        text + "\n",
        "--json: cannot write the summary to stdout",
    )


def main(argv, stdout=None, stderr=None) -> int:
    if stdout is None:
        stdout = sys.stdout
    if stderr is None:
        stderr = sys.stderr
    args, exit_code = _parse_arguments(argv, stdout, stderr)
    if exit_code is not None:
        return exit_code

    if args.status is None and not args.eval_report and not args.telemetry:
        _report_error(
            stderr,
            "no data input; give at least one of "
            "--status, --eval-report, --telemetry",
        )
        return 2

    try:
        status, eval_reports, telemetry_reports = _load_inputs(args)
        check_out_target(args.out, _input_paths(args))
    except InputError as error:
        _report_error(stderr, str(error))
        return 2

    body, sections = render_panels(
        status,
        _labeled(args.eval_report, eval_reports),
        _labeled(args.telemetry, telemetry_reports),
    )
    if args.title is not None:
        title = _argument_text(args.title)
    else:
        title = _status_title(status)
    try:
        write_output(args.out, render_page(title, body))
    except OSError:
        _report_error(
            stderr,
            "--out %s: cannot write the file" % ascii(args.out),
        )
        return 2
    if args.json:
        return _write_summary(stdout, stderr, summarize(title, sections))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
