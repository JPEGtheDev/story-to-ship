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
        stderr.write(_ascii(parser_stderr.getvalue()))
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
    return value


def _check_eval_report(value: dict, where: str) -> None:
    """Require summary.by_harness or cases in an eval report object."""
    summary = value.get("summary")
    has_by_harness = isinstance(summary, dict) and "by_harness" in summary
    if not has_by_harness and "cases" not in value:
        raise InputError(
            "%s: eval report needs summary.by_harness or cases" % where
        )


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
    try:
        write_output(args.out, render_page(title, ""))
    except OSError:
        _report_error(
            stderr,
            "--out %s: cannot write the file" % ascii(args.out),
        )
        return 2
    return 0


def _ascii(text: str) -> str:
    return text.encode("ascii", "backslashreplace").decode("ascii")
