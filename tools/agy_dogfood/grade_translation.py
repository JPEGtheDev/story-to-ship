#!/usr/bin/env python3
"""Stub grader for Antigravity stream-json translation traces."""

import sys


def grade_trace(lines: list[str]) -> tuple[bool, list[str]]:
    """Return stub failure until translation grading is implemented."""
    return (False, ["not implemented"])


def main(argv: list[str]) -> int:
    """CLI entrypoint for grading a stream-json trace file."""
    if len(argv) < 2:
        sys.stderr.write("Usage: grade_translation.py <trace.jsonl>\n")
        return 2
    trace_path = argv[1]
    with open(trace_path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()
    passed, reasons = grade_trace(lines)
    if passed:
        print("PASS")
        return 0
    for reason in reasons:
        print(f"FAIL: {reason}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
