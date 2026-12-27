"""Module entry point for running the portable eval runner CLI."""

from __future__ import annotations

from .cli import main
from .redact import install_excepthook

if __name__ == "__main__":
    install_excepthook()
    raise SystemExit(main())
