"""Claude Code sprint session adapter for story_cost."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from tools.story_cost.jsonl_io import InputError, read_json_object, read_jsonl
from tools.story_cost.schema import (
    AgentModelStats,
    MalformedDiagnostic,
    StoryMetrics,
    VERDICT_KINDS,
    VerdictEvent,
    parse_reasoning_effort,
    safe_pct,
)

MAX_HOPS: int = 10

_HARNESS = "claude-code"
_MODE = "running-a-sprint"
_COORDINATOR_TYPE = "story-coordinator"
_IMPLEMENTER_TYPE = "implementer"
_SYNTHETIC_MODEL = "<synthetic>"
_UNKNOWN = "unknown"
_HANDBACK_TOOL = "SubagentHandback"
_AGENT_PREFIX = "agent-"
_META_SUFFIX = ".meta.json"
_TRANSCRIPT_SUFFIX = ".jsonl"
_MOST_SEVERE_TYPES = frozenset({"code-quality-reviewer", "skill-reviewer"})
_VERDICT_SEVERITY: dict[str, int] = {
    kind: idx for idx, kind in enumerate(VERDICT_KINDS)
}

_STORY_MARKER_RE = re.compile(r"\bSTORY_NUMBER\s*=\s*(\d+)\b")
_STORY_DESC_RE = re.compile(
    r"(?:(?<!\w)#|\bstory\s+)(\d+)\b",
    re.IGNORECASE,
)
_FIX_KEYWORD_RE = re.compile(
    r"(?i)\b(?:fix|fixes|fixed|fixing|round\d*|rework|s2fix)\b"
)
_ANCHORED_VERDICT_RE = re.compile(r"^\s*(?:VERDICT|STATUS)\s*:\s*(.+?)\s*$")


def _to_ascii(value: object) -> str:
    """Convert any value to a plain-ASCII string."""
    return str(value).encode("ascii", "replace").decode("ascii")


def _as_int(value: object) -> int:
    """Return non-negative int value, or 0 for bool/non-int."""
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return max(0, value)


def _extract_user_text(content: object) -> str:
    """Extract plain text from a Claude user message content field."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if (
                isinstance(block, dict)
                and block.get("type") == "text"
                and isinstance(block.get("text"), str)
            ):
                parts.append(block["text"])
        return "\n".join(parts)
    return ""


def _resolve_runner(
    agent_id: str,
    metas: dict[str, dict[str, object]],
) -> str | None:
    """Walk parentAgentId up to a story-coordinator runner, or None if orphan/cyclic."""
    current = agent_id
    seen = {agent_id}
    hops = 0
    while True:
        meta = metas[current]
        parent = meta.get("parentAgentId")
        if not isinstance(parent, str) or not parent:
            agent_type = meta.get("agentType")
            if agent_type == _COORDINATOR_TYPE:
                return current
            return None
        if hops == MAX_HOPS or parent in seen or parent not in metas:
            return None
        seen.add(parent)
        current = parent
        hops += 1


def _extract_story_id(
    runner_id: str,
    meta: dict[str, object],
    records: list[dict[str, object]],
) -> str:
    """Extract story_id from STORY_NUMBER = <N>, meta description, or runner_id."""
    for record in records:
        if record.get("type") != "user":
            continue
        message = record.get("message")
        if not isinstance(message, dict):
            continue
        text = _extract_user_text(message.get("content"))
        match = _STORY_MARKER_RE.search(text)
        if match is not None:
            return match.group(1)

    description = meta.get("description")
    if isinstance(description, str):
        match = _STORY_DESC_RE.search(description)
        if match is not None:
            return match.group(1)

    return runner_id


def _append_timestamp(timestamps: list[str], raw_ts: object) -> None:
    """Append stripped ISO timestamp when raw_ts is a non-empty string."""
    if isinstance(raw_ts, str):
        stripped = raw_ts.strip()
        if stripped:
            timestamps.append(stripped)


@dataclass
class _ModelBucket:
    """Per-(model, reasoning_effort) counters for a single agent transcript."""

    model_calls: int = 0
    fresh_input_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    total_input_tokens: int = 0
    output_tokens: int = 0
    thinking_calls: int = 0


@dataclass
class _MessageOutputs:
    """Handback and text report strings gathered while scanning transcript messages."""

    handback_seen: bool = False
    handback_text: str | None = None
    text_report: str | None = None


@dataclass
class _ParsedTranscript:
    """Parsed token, call, timestamp, verdict, and diagnostic data for one agent."""

    records: list[dict[str, object]] = field(default_factory=list)
    diagnostics: list[MalformedDiagnostic] = field(default_factory=list)
    timestamps: list[str] = field(default_factory=list)
    by_model_effort: dict[tuple[str, str], _ModelBucket] = field(
        default_factory=dict
    )
    model_calls: int = 0
    fresh_input_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    total_input_tokens: int = 0
    output_tokens: int = 0
    thinking_calls: int = 0
    primary_model: str = _UNKNOWN
    final_text: str | None = None


def _process_content_blocks(
    content: list[object],
    msg_key: object,
    has_msg_id: bool,
    thinking_by_msg: dict[object, int],
    seen_thinking_blocks: set[tuple[object, str]],
    seen_content_blocks: set[tuple[object, str]],
    outputs: _MessageOutputs,
) -> None:
    """Deduplicate thinking, handback, and text blocks for one assistant message."""
    msg_text_parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        block_sig = json.dumps(block, sort_keys=True)
        block_key = (msg_key, block_sig)
        block_type = block.get("type")

        if block_type == "thinking":
            thinking_text = block.get("thinking")
            if (
                isinstance(thinking_text, str)
                and thinking_text.strip()
                and block_key not in seen_thinking_blocks
            ):
                seen_thinking_blocks.add(block_key)
                thinking_by_msg[msg_key] = thinking_by_msg.get(msg_key, 0) + 1
            continue

        is_handback = (
            block_type == "tool_use" and block.get("name") == _HANDBACK_TOOL
        )
        text_val = block.get("text")
        is_text = block_type == "text" and isinstance(text_val, str)
        if not (is_handback or is_text):
            continue
        if has_msg_id and block_key in seen_content_blocks:
            continue
        seen_content_blocks.add(block_key)

        if is_handback:
            outputs.handback_seen = True
            tool_input = block.get("input")
            handed_back = (
                tool_input.get("message")
                if isinstance(tool_input, dict)
                else None
            )
            outputs.handback_text = (
                handed_back if isinstance(handed_back, str) else None
            )
        elif isinstance(text_val, str):
            msg_text_parts.append(text_val)

    if msg_text_parts:
        outputs.text_report = "\n".join(msg_text_parts)


def _accumulate_usage_buckets(
    parsed: _ParsedTranscript,
    usage_by_msg: dict[object, dict[str, object]],
    model_by_msg: dict[object, str],
    thinking_by_msg: dict[object, int],
) -> None:
    """Roll deduplicated per-message usage and thinking counts into bucket and totals."""
    for msg_key, usage in usage_by_msg.items():
        model = model_by_msg[msg_key]
        effort = parse_reasoning_effort(model)
        fresh = _as_int(usage.get("input_tokens"))
        cache_write = _as_int(usage.get("cache_creation_input_tokens"))
        cache_read = _as_int(usage.get("cache_read_input_tokens"))
        total_input = fresh + cache_write + cache_read
        output = _as_int(usage.get("output_tokens"))
        thinking = thinking_by_msg.get(msg_key, 0)

        bucket_key = (model, effort)
        bucket = parsed.by_model_effort.get(bucket_key)
        if bucket is None:
            bucket = _ModelBucket()
            parsed.by_model_effort[bucket_key] = bucket

        for target in (bucket, parsed):
            target.model_calls += 1
            target.fresh_input_tokens += fresh
            target.cache_write_tokens += cache_write
            target.cache_read_tokens += cache_read
            target.total_input_tokens += total_input
            target.output_tokens += output
            target.thinking_calls += thinking


def _parse_transcript_records(
    records: list[dict[str, object]],
    diagnostics: list[MalformedDiagnostic],
    fallback_model: str = _UNKNOWN,
) -> _ParsedTranscript:
    """Deduplicate assistant usage/thinking by message.id and collect transcript metrics."""
    parsed = _ParsedTranscript(
        records=records,
        diagnostics=diagnostics,
        primary_model=fallback_model,
    )
    usage_by_msg: dict[object, dict[str, object]] = {}
    model_by_msg: dict[object, str] = {}
    thinking_by_msg: dict[object, int] = {}
    seen_thinking_blocks: set[tuple[object, str]] = set()
    seen_content_blocks: set[tuple[object, str]] = set()
    outputs = _MessageOutputs()

    for line_idx, record in enumerate(records):
        ts = record.get("timestamp")
        if record.get("type") != "assistant":
            _append_timestamp(parsed.timestamps, ts)
            continue

        message = record.get("message")
        if not isinstance(message, dict):
            continue
        raw_model = message.get("model")
        model = raw_model if isinstance(raw_model, str) and raw_model else _UNKNOWN
        if model == _SYNTHETIC_MODEL:
            continue

        _append_timestamp(parsed.timestamps, ts)
        parsed.primary_model = model
        raw_msg_id = message.get("id")
        has_msg_id = isinstance(raw_msg_id, str) and raw_msg_id != ""
        msg_key: object = raw_msg_id if has_msg_id else ("line", line_idx)

        model_by_msg[msg_key] = model
        usage = message.get("usage")
        usage_by_msg[msg_key] = usage if isinstance(usage, dict) else {}

        content = message.get("content")
        if isinstance(content, list):
            _process_content_blocks(
                content=content,
                msg_key=msg_key,
                has_msg_id=has_msg_id,
                thinking_by_msg=thinking_by_msg,
                seen_thinking_blocks=seen_thinking_blocks,
                seen_content_blocks=seen_content_blocks,
                outputs=outputs,
            )

    parsed.final_text = (
        outputs.handback_text if outputs.handback_seen else outputs.text_report
    )
    _accumulate_usage_buckets(parsed, usage_by_msg, model_by_msg, thinking_by_msg)
    return parsed


def _match_non_pass_verdict(value: str) -> str | None:
    """Match an anchored VERDICT:/STATUS: value against non-pass VERDICT_KINDS."""
    upper = value.strip().upper()
    for kind in VERDICT_KINDS:
        if upper == kind or (
            upper.startswith(kind) and not upper[len(kind) : len(kind) + 1].isalnum()
        ):
            return kind
    return None


def _extract_verdict(agent_type: str, final_text: str | None) -> str | None:
    """Return non-pass verdict from anchored VERDICT:/STATUS: lines, else None."""
    if not final_text:
        return None
    candidates: list[str] = []
    for line in final_text.splitlines():
        match = _ANCHORED_VERDICT_RE.match(line)
        if match is not None:
            candidates.append(match.group(1))
    if not candidates:
        return None

    if agent_type in _MOST_SEVERE_TYPES:
        non_pass = [
            matched
            for candidate in candidates
            if (matched := _match_non_pass_verdict(candidate)) is not None
        ]
        if not non_pass:
            return None
        return max(non_pass, key=_VERDICT_SEVERITY.__getitem__)

    return _match_non_pass_verdict(candidates[-1])


def _is_fix_implementer(agent_type: str, description: object) -> bool:
    """Return True if an implementer dispatch description matches rework keywords."""
    if agent_type != _IMPLEMENTER_TYPE or not isinstance(description, str):
        return False
    return _FIX_KEYWORD_RE.search(description) is not None


def _is_human_prompt(record: dict[str, object]) -> bool:
    """Return True for genuine human prompt user records in launcher transcripts."""
    if record.get("type") != "user":
        return False
    if record.get("isSidechain") is True:
        return False
    if record.get("isMeta") is True or record.get("isCompactSummary") is True:
        return False
    origin = record.get("origin")
    if origin is not None and not (
        isinstance(origin, dict) and origin.get("kind") == "human"
    ):
        return False
    message = record.get("message")
    if not isinstance(message, dict):
        return False
    content = message.get("content")
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        if not content:
            return False
        return not any(
            isinstance(block, dict) and block.get("type") == "tool_result"
            for block in content
        )
    return False


def _count_owner_turns(
    launcher_records: list[dict[str, object]],
    story_id: str,
) -> int:
    """Count deduplicated human launcher turns mentioning #<story_id> or story <story_id>."""
    pattern = re.compile(
        rf"(?:(?<!\w)#|\bstory\s+){re.escape(story_id)}(?![A-Za-z0-9_])",
        re.IGNORECASE,
    )
    seen_uuids: set[str] = set()
    turns = 0
    for record in launcher_records:
        if not _is_human_prompt(record):
            continue
        uuid = record.get("uuid")
        if isinstance(uuid, str) and uuid:
            if uuid in seen_uuids:
                continue
            seen_uuids.add(uuid)
        message = record.get("message")
        if not isinstance(message, dict):
            continue
        text = _extract_user_text(message.get("content"))
        if pattern.search(text):
            turns += 1
    return turns


def _wall_clock_minutes(timestamps: list[str]) -> float:
    """Return rounded elapsed minutes between earliest and latest ISO timestamps."""
    parsed_times: list[datetime] = []
    for ts in timestamps:
        try:
            dt = datetime.fromisoformat(ts)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        parsed_times.append(dt)
    if len(parsed_times) < 2:
        return 0.0
    elapsed = (max(parsed_times) - min(parsed_times)).total_seconds()
    return round(max(0.0, elapsed) / 60.0, 1)


def _discover_session_files(
    session_dir: Path,
    recover: bool,
    warnings: list[str] | None,
) -> tuple[
    dict[str, dict[str, object]],
    dict[str, Path],
    list[MalformedDiagnostic],
]:
    """Scan session_dir (or session_dir/subagents) for agent meta and jsonl files."""
    if not session_dir.exists():
        raise InputError(f"Session directory does not exist: {_to_ascii(session_dir)}")
    if not session_dir.is_dir():
        raise InputError(
            f"Session path is not a directory: {_to_ascii(session_dir)}"
        )

    subagents_dir = session_dir / "subagents"
    root = subagents_dir if subagents_dir.is_dir() else session_dir

    metas: dict[str, dict[str, object]] = {}
    transcripts: dict[str, Path] = {}
    meta_diagnostics: list[MalformedDiagnostic] = []

    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        if not entry.is_file() or not entry.name.startswith(_AGENT_PREFIX):
            continue
        name = entry.name
        if name.endswith(_META_SUFFIX):
            agent_id = name[len(_AGENT_PREFIX) : -len(_META_SUFFIX)]
            try:
                metas[agent_id] = read_json_object(entry)
            except InputError as exc:
                if not recover:
                    raise
                diag = MalformedDiagnostic(
                    path=str(entry),
                    line=1,
                    kind="meta_error",
                    error=_to_ascii(exc.message),
                )
                meta_diagnostics.append(diag)
                if warnings is not None:
                    warnings.append(
                        f"Skipping malformed meta file {_to_ascii(entry)}: "
                        f"{_to_ascii(exc.message)}"
                    )
        elif name.endswith(_TRANSCRIPT_SUFFIX):
            agent_id = name[len(_AGENT_PREFIX) : -len(_TRANSCRIPT_SUFFIX)]
            transcripts[agent_id] = entry

    if not metas:
        raise InputError(
            f"No valid agent-*.meta.json files found in {_to_ascii(root)}",
            diagnostic=meta_diagnostics[0] if meta_diagnostics else None,
        )

    return metas, transcripts, meta_diagnostics


def _find_launcher_path(session_dir: Path) -> Path | None:
    """Locate <session-dir>.jsonl beside session_dir or a single non-agent .jsonl inside."""
    beside = session_dir.parent / f"{session_dir.name}{_TRANSCRIPT_SUFFIX}"
    if beside.is_file():
        return beside

    candidates = [
        entry
        for entry in sorted(session_dir.iterdir(), key=lambda p: p.name)
        if entry.is_file()
        and entry.name.endswith(_TRANSCRIPT_SUFFIX)
        and not entry.name.startswith(_AGENT_PREFIX)
    ]
    if len(candidates) == 1:
        return candidates[0]
    return None


def _load_agent_transcript(
    agent_id: str,
    meta: dict[str, object],
    transcript_path: Path | None,
    recover: bool,
    warnings: list[str] | None,
) -> tuple[_ParsedTranscript, bool]:
    """Load and parse one agent's transcript, or return empty parsed metrics if missing."""
    raw_meta_model = meta.get("model")
    fallback_model = (
        raw_meta_model
        if isinstance(raw_meta_model, str) and raw_meta_model
        else _UNKNOWN
    )
    if transcript_path is None:
        if warnings is not None:
            warnings.append(
                f"Missing transcript for agent {_to_ascii(agent_id)}; "
                "counting dispatch with 0 tokens."
            )
        return _ParsedTranscript(primary_model=fallback_model), True

    records, diagnostics = read_jsonl(transcript_path, recover=recover)
    return _parse_transcript_records(records, diagnostics, fallback_model), False


def _merge_agent_model_stats(
    agent_model_map: dict[tuple[str, str, str], AgentModelStats],
    agent_type: str,
    by_model_effort: dict[tuple[str, str], _ModelBucket],
) -> None:
    """Merge one agent's per-(model, effort) buckets into story-level stats."""
    for (model, effort), bucket in by_model_effort.items():
        stats_key = (agent_type, model, effort)
        stats = agent_model_map.get(stats_key)
        if stats is None:
            stats = AgentModelStats(
                agent_type=agent_type,
                model=model,
                reasoning_effort=effort,
                dispatches=0,
                model_calls=0,
                fresh_input_tokens=0,
                cache_write_tokens=0,
                cache_read_tokens=0,
                total_input_tokens=0,
                output_tokens=0,
                thinking_calls=0,
            )
            agent_model_map[stats_key] = stats
        stats.dispatches += 1
        stats.model_calls += bucket.model_calls
        stats.fresh_input_tokens += bucket.fresh_input_tokens
        stats.cache_write_tokens += bucket.cache_write_tokens
        stats.cache_read_tokens += bucket.cache_read_tokens
        stats.total_input_tokens += bucket.total_input_tokens
        stats.output_tokens += bucket.output_tokens
        stats.thinking_calls += bucket.thinking_calls


def _aggregate_story(
    story_id: str,
    runner_ids: list[str],
    member_ids: list[str],
    metas: dict[str, dict[str, object]],
    parsed_by_agent: dict[str, _ParsedTranscript],
    missing_agents: set[str],
    launcher_records: list[dict[str, object]],
    shared_diagnostics: list[MalformedDiagnostic],
) -> StoryMetrics:
    """Aggregate all runners and descendants for one story into a StoryMetrics row."""
    runner_set = set(runner_ids)
    child_dispatches = sum(1 for aid in member_ids if aid not in runner_set)

    model_calls = 0
    fresh_input = 0
    cache_write = 0
    cache_read = 0
    total_input = 0
    output_tokens = 0
    coordinator_input = 0
    fix_dispatches = 0
    rework_input = 0

    verdict_counts: dict[str, int] = {kind: 0 for kind in VERDICT_KINDS}
    verdict_events: list[VerdictEvent] = []
    agent_model_map: dict[tuple[str, str, str], AgentModelStats] = {}
    all_timestamps: list[str] = []
    story_diagnostics: list[MalformedDiagnostic] = []

    for agent_id in sorted(member_ids):
        meta = metas[agent_id]
        raw_type = meta.get("agentType")
        agent_type = raw_type if isinstance(raw_type, str) and raw_type else _UNKNOWN
        parsed = parsed_by_agent[agent_id]

        model_calls += parsed.model_calls
        fresh_input += parsed.fresh_input_tokens
        cache_write += parsed.cache_write_tokens
        cache_read += parsed.cache_read_tokens
        total_input += parsed.total_input_tokens
        output_tokens += parsed.output_tokens
        all_timestamps.extend(parsed.timestamps)
        story_diagnostics.extend(parsed.diagnostics)

        if agent_id in runner_set:
            coordinator_input += parsed.total_input_tokens

        if _is_fix_implementer(agent_type, meta.get("description")):
            fix_dispatches += 1
            rework_input += parsed.total_input_tokens

        verdict = _extract_verdict(agent_type, parsed.final_text)
        if verdict is not None:
            verdict_counts[verdict] += 1
            verdict_events.append(
                VerdictEvent(
                    verdict=verdict,
                    agent_id=agent_id,
                    agent_type=agent_type,
                    model=parsed.primary_model,
                    reasoning_effort=parse_reasoning_effort(parsed.primary_model),
                    total_input_tokens=parsed.total_input_tokens,
                    output_tokens=parsed.output_tokens,
                )
            )

        _merge_agent_model_stats(
            agent_model_map, agent_type, parsed.by_model_effort
        )

    all_diagnostics = story_diagnostics + shared_diagnostics
    sorted_runner_labels = sorted(f"{rid}:{_COORDINATOR_TYPE}" for rid in runner_ids)
    sorted_missing = sorted(aid for aid in member_ids if aid in missing_agents)
    by_agent_model = [
        agent_model_map[key] for key in sorted(agent_model_map.keys())
    ]

    return StoryMetrics(
        story_id=story_id,
        harness=_HARNESS,
        mode=_MODE,
        runners=len(sorted_runner_labels),
        runner_ids=sorted_runner_labels,
        child_dispatches=child_dispatches,
        model_calls=model_calls,
        fresh_input_tokens=fresh_input,
        cache_write_tokens=cache_write,
        cache_read_tokens=cache_read,
        total_input_tokens=total_input,
        output_tokens=output_tokens,
        coordinator_share_pct=safe_pct(coordinator_input, total_input),
        fix_implementer_dispatches=fix_dispatches,
        not_pass_verdicts=sum(verdict_counts.values()),
        verdict_counts=verdict_counts,
        verdict_events=verdict_events,
        rework_token_share_pct=safe_pct(rework_input, total_input),
        owner_turns_mentioning_story=_count_owner_turns(launcher_records, story_id),
        wall_clock_minutes=_wall_clock_minutes(all_timestamps),
        by_agent_model=by_agent_model,
        missing_child_transcripts=sorted_missing,
        malformed_lines=len(all_diagnostics),
        malformed_diagnostics=all_diagnostics,
    )


def _story_sort_key(story_id: str) -> tuple[int, int, str]:
    """Sort numeric story IDs numerically, followed by non-numeric IDs lexically."""
    if story_id.isdigit():
        return (0, int(story_id), "")
    return (1, 0, story_id)


def collect_claude(
    session_dir: Path,
    recover: bool = False,
    story_filter: str | None = None,
    warnings: list[str] | None = None,
) -> list[StoryMetrics]:
    """Collect per-story metrics from a Claude Code sprint session directory."""
    session_path = Path(session_dir)
    metas, transcripts, meta_diagnostics = _discover_session_files(
        session_path, recover=recover, warnings=warnings
    )

    members_by_runner: dict[str, list[str]] = {}
    for agent_id in sorted(metas):
        runner_id = _resolve_runner(agent_id, metas)
        if runner_id is None:
            continue
        members_by_runner.setdefault(runner_id, []).append(agent_id)

    if not members_by_runner:
        return []

    parsed_by_agent: dict[str, _ParsedTranscript] = {}
    missing_agents: set[str] = set()
    story_runners: dict[str, list[str]] = {}

    for runner_id in sorted(members_by_runner):
        parsed, is_missing = _load_agent_transcript(
            runner_id,
            metas[runner_id],
            transcripts.get(runner_id),
            recover=recover,
            warnings=warnings,
        )
        parsed_by_agent[runner_id] = parsed
        if is_missing:
            missing_agents.add(runner_id)
        story_id = _extract_story_id(runner_id, metas[runner_id], parsed.records)
        story_runners.setdefault(story_id, []).append(runner_id)

    selected_stories = sorted(story_runners.keys(), key=_story_sort_key)
    if story_filter is not None:
        selected_stories = [sid for sid in selected_stories if sid == story_filter]
        if not selected_stories:
            return []

    launcher_records: list[dict[str, object]] = []
    launcher_diagnostics: list[MalformedDiagnostic] = []
    launcher_path = _find_launcher_path(session_path)
    if launcher_path is not None:
        launcher_records, launcher_diagnostics = read_jsonl(
            launcher_path, recover=recover
        )

    shared_diagnostics = launcher_diagnostics + meta_diagnostics
    rows: list[StoryMetrics] = []

    for story_id in selected_stories:
        runner_ids = story_runners[story_id]
        member_ids: list[str] = []
        for runner_id in runner_ids:
            for agent_id in members_by_runner[runner_id]:
                member_ids.append(agent_id)
                if agent_id not in parsed_by_agent:
                    parsed, is_missing = _load_agent_transcript(
                        agent_id,
                        metas[agent_id],
                        transcripts.get(agent_id),
                        recover=recover,
                        warnings=warnings,
                    )
                    parsed_by_agent[agent_id] = parsed
                    if is_missing:
                        missing_agents.add(agent_id)

        rows.append(
            _aggregate_story(
                story_id=story_id,
                runner_ids=runner_ids,
                member_ids=member_ids,
                metas=metas,
                parsed_by_agent=parsed_by_agent,
                missing_agents=missing_agents,
                launcher_records=launcher_records,
                shared_diagnostics=shared_diagnostics,
            )
        )

    return rows
