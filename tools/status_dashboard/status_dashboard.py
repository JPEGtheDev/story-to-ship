"""Offline HTML status dashboard generator: inputs, rendering and output."""

import argparse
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
        status, _eval_reports, _telemetry_reports = _load_inputs(args)
    except InputError as error:
        _report_error(stderr, str(error))
        return 2

    title = args.title if args.title is not None else _status_title(status)
    body = render_status(status) if status is not None else ""
    try:
        write_output(args.out, render_page(title, body))
    except OSError:
        _report_error(
            stderr,
            "--out %s: cannot write the file" % ascii(args.out),
        )
        return 2
    return 0
