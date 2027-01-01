"""friction-telemetry command line entry point (stdlib only)."""

from __future__ import annotations

import argparse
import importlib
import sys

from ft_schema import InputError, error_text

PROG = "friction-telemetry"
# Each entry names a module with add_parser(subparsers) -> parser and
# run(args) -> int.
COMMAND_MODULES: tuple[str, ...] = (
    "ft_claim",
    "ft_ingest",
    "ft_verify",
    "ft_summarize",
    "ft_sprawl",
)


class _Parser(argparse.ArgumentParser):
    """Argument parser that reports usage errors and returns exit code 2."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        sys.stderr.write(f"{PROG}: error: {error_text(message)}\n")
        raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=PROG)
    subparsers = parser.add_subparsers(
        dest="command", required=True, parser_class=_Parser
    )
    for name in COMMAND_MODULES:
        module = importlib.import_module(name)
        sub = module.add_parser(subparsers)
        sub.set_defaults(handler=module.run)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code is None else int(exc.code)
    try:
        return args.handler(args)
    except InputError as exc:
        sys.stderr.write(f"{PROG}: error: {error_text(str(exc))}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
