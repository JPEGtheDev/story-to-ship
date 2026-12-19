"""The summarize subcommand: per-session metrics and per-skill claim tallies.

Stdlib only. Output is plain ASCII: JSON uses ensure_ascii, and text
output passes foreign strings through error_text.
"""

from __future__ import annotations

import argparse
import json

from ft_schema import (
    FRICTION_KINDS,
    RESTRICTIONS,
    error_text,
    parse_ts,
    read_jsonl,
    validate_claim,
    validate_event,
)
from ft_verify import (
    INVALID_EVIDENCE,
    UNBACKED_SUBJECTIVE,
    VERIFIED,
    classify_claims,
)

COUNT_KINDS = (
    "compaction",
    "restart",
    "gate_denied",
    "gate_allowed",
    "skill_load",
    "tool_error",
    "quota_exhausted",
)
UNKNOWN_TIER = "unknown"
POLARITY_KEYS = ("helped", "hurt", "neutral")


def add_parser(subparsers) -> argparse.ArgumentParser:
    sub = subparsers.add_parser(
        "summarize", help="per-session metrics and per-skill claim tallies"
    )
    sub.add_argument("--events", required=True)
    sub.add_argument("--claims")
    sub.add_argument("--json", action="store_true")
    return sub


def _dedupe(events: list[dict]) -> list[dict]:
    """Keep the first event of each (event_id, session_id) pair."""
    seen: set[tuple[str, str]] = set()
    kept: list[dict] = []
    for event in events:
        key = (event["event_id"], event["session_id"])
        if key not in seen:
            seen.add(key)
            kept.append(event)
    return kept


def _zero(keys: tuple[str, ...]) -> dict[str, int]:
    return {key: 0 for key in keys}


def _denial_rate(events: list[dict]) -> float:
    denied = sum(1 for event in events if event["kind"] == "gate_denied")
    return denied / len(events)


def _drift(ordered: list[dict]) -> tuple[float | None, ...]:
    """Return (early rate, late rate, drift delta) by median-index split."""
    n = len(ordered)
    if n < 2:
        return None, None, None
    early_raw = _denial_rate(ordered[: n // 2])
    late_raw = _denial_rate(ordered[n // 2 :])
    return (
        round(early_raw, 4),
        round(late_raw, 4),
        round(late_raw - early_raw, 4),
    )


def _span_seconds(events: list[dict]) -> int | float:
    if len(events) < 2:
        return 0
    times = [parse_ts(event["ts"]) for event in events]
    seconds = round((max(times) - min(times)).total_seconds(), 3)
    return int(seconds) if seconds == int(seconds) else seconds


def _tier_counts(events: list[dict]) -> dict[str, int]:
    tiers: dict[str, int] = {}
    for event in events:
        if event["kind"] != "quota_exhausted":
            continue
        tier = event.get("model_tier")
        key = UNKNOWN_TIER if tier is None else tier
        tiers[key] = tiers.get(key, 0) + 1
    return tiers


def _session_object(session_id: str, events: list[dict]) -> dict:
    # sorted() is stable, so equal timestamps keep file order.
    ordered = sorted(events, key=lambda event: parse_ts(event["ts"]))
    early, late, drift = _drift(ordered)
    harnesses = sorted({event["harness"] for event in events})
    obj: dict = {
        "session_id": session_id,
        "harness": ",".join(harnesses),
        "event_count": len(events),
        "span_seconds": _span_seconds(events),
    }
    for kind in COUNT_KINDS:
        obj[kind] = sum(1 for event in events if event["kind"] == kind)
    obj["quota_exhausted_by_tier"] = _tier_counts(events)
    obj["early_gate_denial_rate"] = early
    obj["late_gate_denial_rate"] = late
    obj["drift_delta"] = drift
    return obj


def _sessions(events: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for event in events:
        groups.setdefault(event["session_id"], []).append(event)
    return [_session_object(sid, groups[sid]) for sid in sorted(groups)]


def _new_skill() -> dict:
    return {
        "verified": {
            "polarity": _zero(POLARITY_KEYS),
            "restriction_counts": _zero(RESTRICTIONS),
            "friction_kind_counts": _zero(FRICTION_KINDS),
            "evidence": set(),
        },
        "subjective": {
            "count": 0,
            "restriction_counts": _zero(RESTRICTIONS),
            "friction_kind_counts": _zero(FRICTION_KINDS),
        },
        "rejected": {"invalid_evidence_claims": 0},
    }


def _tally_skills(rows: list[tuple[dict, str, list[str]]]) -> dict:
    tallies: dict[str, dict] = {}
    for claim, status, _bad in rows:
        skill = tallies.setdefault(claim["skill"], _new_skill())
        if status == INVALID_EVIDENCE:
            skill["rejected"]["invalid_evidence_claims"] += 1
        elif status == VERIFIED:
            block = skill["verified"]
            block["polarity"][claim["polarity"]] += 1
            block["restriction_counts"][claim["restriction_level"]] += 1
            block["friction_kind_counts"][claim["friction_kind"]] += 1
            block["evidence"].update(claim["evidence_ids"])
        elif status == UNBACKED_SUBJECTIVE:
            block = skill["subjective"]
            block["count"] += 1
            block["restriction_counts"][claim["restriction_level"]] += 1
            block["friction_kind_counts"][claim["friction_kind"]] += 1
    return {name: _render_skill(tallies[name]) for name in sorted(tallies)}


def _render_skill(skill: dict) -> dict:
    verified = skill["verified"]
    return {
        "verified": {
            **verified["polarity"],
            "restriction_counts": verified["restriction_counts"],
            "friction_kind_counts": verified["friction_kind_counts"],
            "evidence_ids": sorted(verified["evidence"]),
        },
        "subjective": skill["subjective"],
        "rejected": skill["rejected"],
    }


def _rate_text(value: float | None) -> str:
    return "n/a" if value is None else str(value)


def _kv(keys: tuple[str, ...], counts: dict) -> str:
    return " ".join(f"{key}={counts[key]}" for key in keys)


def _session_text(obj: dict) -> list[str]:
    tiers = obj["quota_exhausted_by_tier"]
    tier_text = " ".join(
        f"{error_text(tier)}={tiers[tier]}" for tier in sorted(tiers)
    )
    return [
        f"session {error_text(obj['session_id'])} "
        f"harness={error_text(obj['harness'])} "
        f"events={obj['event_count']} span_seconds={obj['span_seconds']}",
        _kv(COUNT_KINDS, obj),
        f"quota_exhausted_by_tier: {tier_text or 'none'}",
        "gate_denial_rate "
        f"early={_rate_text(obj['early_gate_denial_rate'])} "
        f"late={_rate_text(obj['late_gate_denial_rate'])} "
        f"drift_delta={_rate_text(obj['drift_delta'])}",
    ]


def _skill_text(name: str, skill: dict) -> list[str]:
    verified = skill["verified"]
    subjective = skill["subjective"]
    ids = ",".join(error_text(item) for item in verified["evidence_ids"])
    return [
        f"skill {error_text(name)}",
        f"verified helped={verified['helped']} hurt={verified['hurt']} "
        f"neutral={verified['neutral']}",
        "verified restriction "
        + _kv(RESTRICTIONS, verified["restriction_counts"]),
        "verified friction_kinds "
        + _kv(FRICTION_KINDS, verified["friction_kind_counts"]),
        f"verified evidence_ids {ids or 'none'}",
        f"subjective count={subjective['count']}",
        "subjective restriction "
        + _kv(RESTRICTIONS, subjective["restriction_counts"]),
        "subjective friction_kinds "
        + _kv(FRICTION_KINDS, subjective["friction_kind_counts"]),
        "rejected invalid_evidence_claims="
        f"{skill['rejected']['invalid_evidence_claims']}",
    ]


def _print_text(sessions: list[dict], skills: dict) -> None:
    print(f"sessions: {len(sessions)}")
    for obj in sessions:
        for line in _session_text(obj):
            print(line)
    print(f"skills: {len(skills)}")
    for name, skill in skills.items():
        for line in _skill_text(name, skill):
            print(line)


def _print_json(sessions: list[dict], skills: dict) -> None:
    obj = {"sessions": sessions, "skills": skills}
    print(
        json.dumps(
            obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True
        )
    )


def run(args: argparse.Namespace) -> int:
    events = _dedupe(
        [obj for _line, obj in read_jsonl(args.events, validate_event)]
    )
    sessions = _sessions(events)
    skills: dict = {}
    if args.claims is not None:
        claims = [
            obj for _line, obj in read_jsonl(args.claims, validate_claim)
        ]
        skills = _tally_skills(classify_claims(events, claims))
    if args.json:
        _print_json(sessions, skills)
    else:
        _print_text(sessions, skills)
    return 0
