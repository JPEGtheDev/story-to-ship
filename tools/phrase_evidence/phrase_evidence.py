#!/usr/bin/env python3
"""Phrase evidence tool: scans text for phrases and reports their positions.

This module is a stub. Behavior is not implemented yet.
"""

from __future__ import annotations

import sys


def scan(text: str) -> list[tuple[int, str]]:
    """Return (offset, phrase) pairs found in text. Stub: returns an empty list."""
    return []


def main(argv: list[str]) -> int:
    """Command-line entry point. Stub: returns 0."""
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
