"""Offline HTML status dashboard generator: arguments and input loading."""

import argparse
import contextlib
import html
import io
import json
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


NO_DATA_MESSAGE = (
    "status-dashboard: error: no data input; give at least one of "
    "--status, --eval-report, --telemetry\n"
)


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


def _load_inputs(args) -> None:
    """Load every provided input in order; the first bad input raises."""
    if args.status is not None:
        load_json_input(args.status, "--status")
    for path in args.eval_report or ():
        load_json_input(path, "--eval-report")
    for path in args.telemetry or ():
        load_json_input(path, "--telemetry")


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


def main(argv, stdout=None, stderr=None) -> int:
    if stdout is None:
        stdout = sys.stdout
    if stderr is None:
        stderr = sys.stderr
    args, exit_code = _parse_arguments(argv, stdout, stderr)
    if exit_code is not None:
        return exit_code

    if args.status is None and not args.eval_report and not args.telemetry:
        stderr.write(NO_DATA_MESSAGE)
        return 2

    try:
        _load_inputs(args)
    except InputError as error:
        stderr.write("status-dashboard: error: %s\n" % error)
        return 2

    with open(args.out, "w", encoding="ascii") as handle:
        handle.write("<!DOCTYPE html>\n")
    return 0


def _ascii(text: str) -> str:
    return text.encode("ascii", "backslashreplace").decode("ascii")
