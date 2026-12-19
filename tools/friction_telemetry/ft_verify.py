"""The verify subcommand: check claims against cited events (stdlib only)."""

from __future__ import annotations

import argparse
import json

from ft_schema import (
    InputError,
    error_text,
    read_jsonl,
    validate_claim,
    validate_event,
)

VERIFIED = "VERIFIED"
UNBACKED_SUBJECTIVE = "UNBACKED_SUBJECTIVE"
INVALID_EVIDENCE = "INVALID_EVIDENCE"
STATUSES = (VERIFIED, UNBACKED_SUBJECTIVE, INVALID_EVIDENCE)


def add_parser(subparsers) -> argparse.ArgumentParser:
    sub = subparsers.add_parser("verify", help="check claims against events")
    sub.add_argument("--events", required=True)
    sub.add_argument("--claims", required=True)
    sub.add_argument("--require-backed", action="store_true")
    sub.add_argument("--json", action="store_true")
    return sub


def _event_pairs(events: list[dict]) -> set[tuple[str, str]]:
    return {(event["event_id"], event["session_id"]) for event in events}


def _classify_one(
    claim: dict, pairs: set[tuple[str, str]]
) -> tuple[str, list[str]]:
    cited = claim["evidence_ids"]
    if not cited:
        return UNBACKED_SUBJECTIVE, []
    session = claim["session_id"]
    bad: list[str] = []
    for event_id in cited:
        if (event_id, session) not in pairs and event_id not in bad:
            bad.append(event_id)
    if bad:
        return INVALID_EVIDENCE, bad
    return VERIFIED, []


def classify_claims(
    events: list[dict], claims: list[dict]
) -> list[tuple[dict, str, list[str]]]:
    """Return (claim, status, bad_ids) for each claim, in claim order."""
    pairs = _event_pairs(events)
    result: list[tuple[dict, str, list[str]]] = []
    for claim in claims:
        status, bad = _classify_one(claim, pairs)
        result.append((claim, status, bad))
    return result


def _counts(rows: list[tuple[dict, str, list[str]]]) -> dict[str, int]:
    counts = {status: 0 for status in STATUSES}
    for _claim, status, _bad in rows:
        counts[status] += 1
    return counts


def _print_text(
    rows: list[tuple[dict, str, list[str]]], counts: dict[str, int]
) -> None:
    for claim, status, bad in rows:
        parts = [
            error_text(claim["claim_id"]),
            status,
            error_text(claim["session_id"]),
            error_text(claim["skill"]),
        ]
        if status == INVALID_EVIDENCE:
            ids = ",".join(error_text(item) for item in bad)
            parts.append(f"bad_evidence_ids={ids}")
        print(" ".join(parts))
    print(
        f"verified={counts[VERIFIED]} "
        f"unbacked_subjective={counts[UNBACKED_SUBJECTIVE]} "
        f"invalid_evidence={counts[INVALID_EVIDENCE]}"
    )


def _print_json(
    rows: list[tuple[dict, str, list[str]]], counts: dict[str, int]
) -> None:
    obj = {
        "claims": [
            {
                "claim_id": claim["claim_id"],
                "status": status,
                "session_id": claim["session_id"],
                "skill": claim["skill"],
                "bad_evidence_ids": bad,
            }
            for claim, status, bad in rows
        ],
        "counts": counts,
    }
    print(
        json.dumps(
            obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True
        )
    )


def run(args: argparse.Namespace) -> int:
    events = [obj for _line, obj in read_jsonl(args.events, validate_event)]
    claims = [obj for _line, obj in read_jsonl(args.claims, validate_claim)]
    rows = classify_claims(events, claims)
    counts = _counts(rows)
    if args.json:
        _print_json(rows, counts)
    else:
        _print_text(rows, counts)
    if counts[INVALID_EVIDENCE] > 0:
        return 1
    if args.require_backed and counts[UNBACKED_SUBJECTIVE] > 0:
        return 1
    return 0
