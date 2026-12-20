"""The claim subcommand: append one friction claim line (stdlib only)."""

from __future__ import annotations

import argparse
import json
import uuid

from ft_schema import (
    FRICTION_KINDS,
    POLARITIES,
    RESTRICTIONS,
    SCHEMA_VERSION,
    InputError,
    validate_claim,
)

_NEWLINE = b"\n"


def add_parser(subparsers) -> argparse.ArgumentParser:
    sub = subparsers.add_parser("claim", help="append a friction claim")
    sub.add_argument("--out", required=True)
    sub.add_argument("--session-id", required=True)
    sub.add_argument("--skill", required=True)
    sub.add_argument("--polarity", required=True, choices=POLARITIES)
    sub.add_argument("--restriction", required=True, choices=RESTRICTIONS)
    sub.add_argument("--kind", required=True, choices=FRICTION_KINDS)
    sub.add_argument("--summary", required=True)
    sub.add_argument("--evidence-id", action="append", default=None)
    sub.add_argument("--suggested-change", default=None)
    return sub


def _check_text(option: str, value: str, *, allow_blank: bool) -> None:
    if not value.isascii():
        raise InputError(f"{option}: non-ASCII text is not allowed")
    if not allow_blank and not value.strip():
        raise InputError(f"{option}: must not be empty")


def _check_inputs(args: argparse.Namespace) -> None:
    _check_text("--session-id", args.session_id, allow_blank=False)
    _check_text("--skill", args.skill, allow_blank=False)
    _check_text("--summary", args.summary, allow_blank=False)
    for item in args.evidence_id or []:
        _check_text("--evidence-id", item, allow_blank=True)
    if args.suggested_change is not None:
        _check_text(
            "--suggested-change", args.suggested_change, allow_blank=True
        )


def _build_claim(args: argparse.Namespace) -> dict:
    _check_inputs(args)
    evidence = args.evidence_id or []
    obj: dict = {
        "schema_version": SCHEMA_VERSION,
        "claim_id": uuid.uuid4().hex,
        "session_id": args.session_id,
        "polarity": args.polarity,
        "restriction_level": args.restriction,
        "friction_kind": args.kind,
        "skill": args.skill,
        "summary": args.summary,
        "evidence_ids": list(evidence),
    }
    if args.suggested_change is not None:
        obj["suggested_change"] = args.suggested_change
    problems = validate_claim(obj)
    if problems:
        raise InputError(problems[0])
    return obj


def _append_line(path: str, line: bytes) -> None:
    try:
        with open(path, "ab+") as handle:
            handle.seek(0, 2)
            if handle.tell() > 0:
                handle.seek(-1, 2)
                if handle.read(1) != _NEWLINE:
                    handle.write(_NEWLINE)
            handle.write(line)
    except OSError:
        raise InputError(f"{path}: cannot write file") from None


def run(args: argparse.Namespace) -> int:
    obj = _build_claim(args)
    line = (
        json.dumps(
            obj,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )
        + "\n"
    ).encode("ascii")
    _append_line(args.out, line)
    print(obj["claim_id"])
    return 0
