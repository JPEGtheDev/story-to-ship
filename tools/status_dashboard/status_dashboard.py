"""Offline HTML status dashboard generator (argument parsing only)."""

import argparse
import contextlib
import io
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

    with open(args.out, "w", encoding="ascii") as handle:
        handle.write("<!DOCTYPE html>\n")
    return 0


def _ascii(text: str) -> str:
    return text.encode("ascii", "backslashreplace").decode("ascii")
