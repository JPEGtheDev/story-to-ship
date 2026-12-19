"""Offline HTML status dashboard generator: inputs, rendering and output."""

import argparse
import collections
import contextlib
import errno
import html
import io
import json
import os
import sys


class InputError(Exception):
    """Raised when the dashboard inputs are invalid."""


class _SingleValueAction(argparse.Action):
    """Accepts an option once; a repeated option is a parse error."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            raise argparse.ArgumentError(self, "given more than once")
        setattr(namespace, self.dest, values)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="status-dashboard",
        allow_abbrev=False,
        description="Write an offline HTML status dashboard.",
    )
    parser.add_argument(
        "--out", required=True, metavar="PATH", help="HTML file to write"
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
    parser.add_argument("--title", metavar="TEXT", help="page title")
    parser.add_argument(
        "--json",
        action="store_true",
        help="JSON summary output (not yet written)",
    )
    return parser


def _stderr_ascii(text: str) -> str:
    """Return text with non-ASCII characters as backslash escapes."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


def _report_error(stderr, message: str) -> None:
    """Write one error line in the tool's standard prefix form."""
    stderr.write("status-dashboard: error: %s\n" % message)


def _parse_arguments(argv, stdout, stderr):
    """Return (args, None), or (None, exit code) when parsing ends the run."""
    parser = build_parser()
    parser_stderr = io.StringIO()
    try:
        with contextlib.redirect_stdout(stdout):
            with contextlib.redirect_stderr(parser_stderr):
                args = parser.parse_args(argv)
    except SystemExit as exit_request:
        return None, int(exit_request.code or 0)
    finally:
        stderr.write(_stderr_ascii(parser_stderr.getvalue()))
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


def load_json_input(path: str, flag: str) -> dict:
    """Read one JSON object input; raise InputError naming flag and path."""
    where = "%s %s" % (flag, ascii(path))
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
    if flag == "--eval-report":
        _check_eval_report(value, where)
    if flag == "--status":
        _check_status(value, where)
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


def _is_string_list(value) -> bool:
    return isinstance(value, list) and all(
        isinstance(item, str) for item in value
    )


def _check_value(where, field, value, valid, expected) -> None:
    """Raise InputError unless value is null (missing) or valid."""
    if value is not None and not valid(value):
        _type_error(where, field, expected)


def _mapping(value, field: str, where: str) -> dict:
    """Return value as a mapping; null counts as an empty mapping."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        _type_error(where, field, "a mapping")
    return value


def _check_stats(entry, path: str, where: str) -> None:
    """Check one by_harness entry or case arm (D4 per-field types)."""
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
            _is_number,
            "a number",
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
            _is_number,
            "a number",
        )
        for arm, stats in arms.items():
            if arm != "ablation_delta":
                _check_stats(stats, "%s.%s" % (entry_path, arm), where)


def _check_eval_fields(report: dict, where: str) -> None:
    """Check the D4 field types of an eval report (null means missing)."""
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
    summary = _mapping(report.get("summary"), "summary", where)
    by_harness = _mapping(
        summary.get("by_harness"), "summary.by_harness", where
    )
    for name, entry in by_harness.items():
        _check_stats(entry, "summary.by_harness.%s" % name, where)
    cases = _mapping(report.get("cases"), "cases", where)
    for case, harnesses in cases.items():
        _check_case(case, harnesses, where)


_STATUS_TEXT_FIELDS = ("page_title", "as_of", "working", "needs_you")
_STATUS_LIST_FIELDS = (
    "ready_to_merge",
    "open_questions",
    "waiting_on_runners",
)


def _type_error(where: str, field: str, expected: str) -> None:
    raise InputError("%s: field %s must be %s" % (where, field, expected))


def _check_status(status: dict, where: str) -> None:
    """Check the field types of a status object (D4); raise InputError."""
    for field in _STATUS_TEXT_FIELDS:
        value = status.get(field)
        if value is not None and not isinstance(value, str):
            _type_error(where, field, "a string")
    for field in _STATUS_LIST_FIELDS:
        _check_status_list(status.get(field), field, where)
    for question in status.get("open_questions") or ():
        _check_options(question.get("options"), where)
    for item in status.get("ready_to_merge") or ():
        _check_pr_number(item.get("pr_number"), where)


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


def _check_options(options, where: str) -> None:
    """Require options to be a string or a list of strings."""
    if options is None or isinstance(options, str):
        return
    if not isinstance(options, list) or not all(
        isinstance(option, str) for option in options
    ):
        _type_error(where, "options", "a list of strings or a string")


def _check_pr_number(value, where: str) -> None:
    """Require pr_number to be an integer or a string (bool is rejected)."""
    if value is None or isinstance(value, str):
        return
    if isinstance(value, bool) or not isinstance(value, int):
        _type_error(where, "pr_number", "an integer or a string")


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
    text = esc(as_of)
    return '<p class="meta">As of %s</p>' % text if text else ""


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
    return "".join(
        (
            _meta(status.get("as_of")),
            _section("Working", _line(esc(status.get("working")))),
            _section("Needs you", _line(esc(status.get("needs_you")))),
            _ready_section(status.get("ready_to_merge") or ()),
            _questions_section(status.get("open_questions") or ()),
            _waiting_section(status.get("waiting_on_runners") or ()),
        )
    )


def unique_stems(paths) -> list:
    """Return one label stem per path (D1): repeats get " #2", " #3", ..."""
    used = set()
    stems = []
    for path in paths:
        base = os.path.splitext(os.path.basename(path))[0]
        label, count = base, 1
        while label in used:
            count += 1
            label = "%s #%d" % (base, count)
        used.add(label)
        stems.append(label)
    return stems


def _report_harnesses(report: dict) -> set:
    """Return the harness names a report mentions in its summary or cases."""
    names = set((report.get("summary") or {}).get("by_harness") or {})
    for harnesses in (report.get("cases") or {}).values():
        names.update(harnesses)
    return names


def _harness_counts(reports) -> collections.Counter:
    """Count in how many reports each harness name appears."""
    counts = collections.Counter()
    for _stem, report in reports:
        counts.update(_report_harnesses(report))
    return counts


def _label(counts, stem: str, harness: str) -> str:
    """Return the D16 label: bare name unless several reports share it."""
    if counts[harness] > 1:
        return "%s (%s)" % (harness, stem)
    return harness


def _cell(text) -> str:
    return "<td>%s</td>" % esc(text)


def _row(cells) -> str:
    return "<tr>%s</tr>" % "".join(_cell(cell) for cell in cells)


def _header(names) -> str:
    return "<tr>%s</tr>" % "".join("<th>%s</th>" % esc(n) for n in names)


def _table(headers, rows) -> str:
    body = "".join(_row(cells) for cells in rows)
    return '<div class="table-wrap"><table>%s%s</table></div>' % (
        _header(headers),
        body,
    )


def _count(stats: dict, key: str) -> int:
    return stats.get(key) or 0


def _format_rate(rate) -> str:
    return "UNSCORED" if rate is None else "%.0f%%" % (rate * 100)


def _format_score(score) -> str:
    return "UNSCORED" if score is None else "%.2f" % score


def _format_delta(delta) -> str:
    return "n/a" if delta is None else "%+.2f" % delta


def _format_arm(arm) -> str:
    """Return "PASS% (passed/scored, mean)", UNSCORED, or "-" when absent."""
    if arm is None:
        return "-"
    scored = _count(arm, "scored_runs")
    rate, mean = arm.get("pass_rate"), arm.get("mean_score")
    if not scored or rate is None or mean is None:
        return "UNSCORED"
    return "%s (%d/%d, %.2f)" % (
        _format_rate(rate),
        _count(arm, "passed_runs"),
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


def _summary_table(reports, counts) -> str:
    """Return the summary table, or nothing when no report has by_harness."""
    rows = []
    for stem, report in reports:
        by_harness = (report.get("summary") or {}).get("by_harness") or {}
        for harness, stats in by_harness.items():
            label = _label(counts, stem, harness)
            rows.append(
                (
                    label,
                    [label]
                    + [
                        str(_count(stats, key))
                        for key in (
                            "runs",
                            "scored_runs",
                            "unscored_runs",
                            "passed_runs",
                        )
                    ]
                    + [
                        _format_rate(stats.get("pass_rate")),
                        _format_score(stats.get("mean_score")),
                        _format_delta(stats.get("ablation_delta")),
                    ],
                )
            )
    if not rows:
        return ""
    rows.sort(key=lambda pair: pair[0])
    return _table(_SUMMARY_HEADERS, [cells for _label_text, cells in rows])


_ARM_ORDER = ("with", "without")


def _arm_names(reports) -> list:
    """Return arm names: "with" and "without" first, then the rest sorted."""
    names = set()
    for _stem, report in reports:
        for harnesses in (report.get("cases") or {}).values():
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


def _cases_of(report: dict) -> dict:
    """Return a report's cases mapping; absent means empty."""
    return report.get("cases") or {}


def _cases_table(reports, counts) -> str:
    """Return the cases table under its heading, or nothing without cases."""
    if not any(report.get("cases") for _stem, report in reports):
        return ""
    arms = _arm_names(reports)
    headers = ["Case", "Harness"] + arms + ["Ablation delta"]
    return "<h3>Cases</h3>" + _table(
        headers, _case_rows(reports, counts, arms)
    )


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
    return '<p class="meta">%s</p>' % esc(text)


def render_eval(reports) -> str:
    """Return the eval panel fragment for (stem, report) pairs in order."""
    counts = _harness_counts(reports)
    parts = ["<h2>Eval pass rates</h2>"]
    parts += [_meta_line(stem, report) for stem, report in reports]
    parts.append(_summary_table(reports, counts))
    parts.append(_cases_table(reports, counts))
    return "".join(parts)


def render_body(status, reports) -> str:
    """Return the body fragment: status panel, then eval panel if any."""
    parts = []
    if status is not None:
        parts.append(render_status(status))
    if reports:
        parts.append(render_eval(reports))
    return "".join(parts)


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
  --rec: #e9f3f6;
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
    --line: #2c3442; --accent: #6fbfd8; --rec: #183039;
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
.card p { margin: 4px 0; }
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


def write_output(path: str, text: str) -> None:
    """Write text as ASCII to path, creating missing parent folders.

    Raise OSError for a path that names a folder (ends with a separator).
    """
    if not os.path.basename(path):
        raise IsADirectoryError(
            errno.EISDIR, "output path names a folder", path
        )
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(text.encode("ascii"))


def _status_title(status) -> str:
    """Return the status object's non-empty page_title, else the default."""
    if status is not None:
        page_title = status.get("page_title")
        if isinstance(page_title, str) and page_title:
            return page_title
    return DEFAULT_TITLE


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
        status, eval_reports, _telemetry_reports = _load_inputs(args)
    except InputError as error:
        _report_error(stderr, str(error))
        return 2

    title = args.title if args.title is not None else _status_title(status)
    stems = unique_stems(args.eval_report or ())
    body = render_body(status, list(zip(stems, eval_reports)))
    try:
        write_output(args.out, render_page(title, body))
    except OSError:
        _report_error(
            stderr,
            "--out %s: cannot write the file" % ascii(args.out),
        )
        return 2
    return 0
