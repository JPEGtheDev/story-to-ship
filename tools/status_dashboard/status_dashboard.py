"""Offline HTML status dashboard generator (signature stubs only)."""

import argparse


class InputError(Exception):
    """Raised when the dashboard inputs are invalid."""


def build_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(prog="status-dashboard")


def main(argv, stdout=None, stderr=None) -> int:
    return 1
