"""Chunk a commit range into behavior-index chunks (stub, no behavior yet)."""

import sys


class ChunkError(Exception):
    """Raised when the commit range cannot be resolved."""


def chunk_range(repo, start, end, out_dir, tests_dir, cap=200):
    return {"start": start, "end": end, "chunks": []}


def main(argv):
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
