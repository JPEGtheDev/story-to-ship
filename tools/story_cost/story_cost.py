#!/usr/bin/env python3
"""CLI entry point for the cross-harness per-story cost and friction analyzer."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from pathlib import Path
import sys

if __package__ in (None, ""):
    _REPO_ROOT = str(Path(__file__).resolve().parents[2])
    if _REPO_ROOT not in sys.path:
        sys.path.insert(0, _REPO_ROOT)

from tools.story_cost.antigravity_adapter import collect_antigravity  # noqa: E402
from tools.story_cost.claude_adapter import collect_claude  # noqa: E402
from tools.story_cost.jsonl_io import InputError  # noqa: E402
from tools.story_cost.schema import (  # noqa: E402
    StoryMetrics,
    format_csv,
    format_jsonl,
    format_table,
    to_ascii,
)

_FORMATTERS: dict[str, Callable[[list[StoryMetrics]], str]] = {
    "jsonl": format_jsonl,
    "csv": format_csv,
    "table": format_table,
}


def _write_stderr(message: object) -> None:
    """Write a single plain-ASCII line to stderr."""
    sys.stderr.write(f"{to_ascii(message)}\n")


def _validate_args(args: argparse.Namespace) -> str | None:
    """Return a plain-ASCII diagnostic when CLI flag combinations are invalid."""
    if args.claude is not None:
        if not args.claude.strip():
            return "--claude path must not be empty."
        if args.brain_dir is not None:
            return "--brain-dir is only valid with --antigravity, not --claude."
        if args.start_step is not None or args.end_step is not None:
            return (
                "--start-step and --end-step are only valid with --antigravity, "
                "not --claude."
            )
        return None

    if not args.antigravity.strip():
        return "--antigravity path must not be empty."
    if args.brain_dir is None:
        return "--brain-dir is required when --antigravity is specified."
    if not args.brain_dir.strip():
        return "--brain-dir path must not be empty."
    if (
        args.start_step is not None
        and args.end_step is not None
        and args.start_step > args.end_step
    ):
        return (
            f"Invalid step range: --start-step ({args.start_step}) "
            f"exceeds --end-step ({args.end_step})."
        )
    return None


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="story_cost",
        description=(
            "Analyze per-story token spend, rework, and friction from "
            "Claude Code or Antigravity transcripts."
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--claude",
        metavar="SESSION_DIR",
        help="Path to a Claude Code sprint session directory.",
    )
    source.add_argument(
        "--antigravity",
        metavar="TRANSCRIPT_JSONL",
        help="Path to an Antigravity root transcript.jsonl file.",
    )
    parser.add_argument(
        "--brain-dir",
        metavar="BRAIN_DIR",
        help="Path to the Antigravity brain directory (required with --antigravity).",
    )
    parser.add_argument(
        "--story",
        metavar="STORY_ID",
        help="Optional story ID filter (or story label for Antigravity).",
    )
    parser.add_argument(
        "--start-step",
        type=int,
        metavar="STEP",
        help="Inclusive start step_index slice (Antigravity only).",
    )
    parser.add_argument(
        "--end-step",
        type=int,
        metavar="STEP",
        help="Inclusive end step_index slice (Antigravity only).",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=tuple(_FORMATTERS),
        default="jsonl",
        help="Output format: jsonl (default), csv, or table.",
    )
    parser.add_argument(
        "--recover",
        action="store_true",
        help="Skip malformed JSONL lines and record diagnostics instead of failing.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the story_cost CLI and return an exit status code."""
    parser = build_parser()
    try:
        args = parser.parse_args(None if argv is None else list(argv))
    except SystemExit as exc:
        if exc.code is None:
            return 0
        if isinstance(exc.code, int) and not isinstance(exc.code, bool):
            return exc.code
        return 2

    validation_error = _validate_args(args)
    if validation_error is not None:
        _write_stderr(f"error: {validation_error}")
        return 2

    warnings: list[str] = []
    try:
        if args.claude is not None:
            rows = collect_claude(
                Path(args.claude),
                recover=args.recover,
                story_filter=args.story,
                warnings=warnings,
            )
        else:
            rows = collect_antigravity(
                Path(args.antigravity),
                Path(args.brain_dir),
                story_id=args.story,
                start_step=args.start_step,
                end_step=args.end_step,
                recover=args.recover,
                warnings=warnings,
            )
    except InputError as exc:
        _write_stderr(f"error: {exc.message}")
        return 2

    for warning in warnings:
        _write_stderr(f"warning: {warning}")

    formatter = _FORMATTERS[args.output_format]
    sys.stdout.write(formatter(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
