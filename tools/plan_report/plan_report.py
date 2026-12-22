#!/usr/bin/env python3
"""Reports on a plan file. It does not block."""

import sys
import typing


class Finding(typing.NamedTuple):
    line: int
    rule: str
    message: str


def report(text):
    return []


def main(argv):
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
