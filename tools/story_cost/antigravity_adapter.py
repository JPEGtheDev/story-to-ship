"""Antigravity brain transcript adapter for story_cost."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from tools.story_cost.jsonl_io import InputError, read_jsonl
from tools.story_cost.schema import (
    VERDICT_KINDS,
    AgentModelStats,
    MalformedDiagnostic,
    StoryMetrics,
    VerdictEvent,
    parse_reasoning_effort,
    safe_pct,
    to_ascii,
)

MAX_HOPS: int = 10

_STORY_COORDINATOR_TYPE = "story-coordinator"

_VERDICT_PATTERN = re.compile(
    rf"^\s*(?:VERDICT|STATUS)\s*:\s*({'|'.join(re.escape(kind) for kind in VERDICT_KINDS)})\b",
    re.MULTILINE | re.IGNORECASE,
)
_PASS_VERDICT_PATTERN = re.compile(
    r"^\s*(?:VERDICT|STATUS)\s*:\s*(?:PASS|APPROVE\s+WITH\s+NITS|APPROVE|ACCEPTED|DONE)(?!\w)",
    re.MULTILINE | re.IGNORECASE,
)
_FIX_KEYWORD_PATTERN = re.compile(
    r"\b(?:fix|rework|round|s2fix)\b",
    re.IGNORECASE,
)
_NON_FIX_ROLE_KEYWORDS = (
    "reviewer",
    "test-writer",
    "research",
    "architect",
    "coordinator",
)


def _resolve_root_folder_id(transcript_path: Path, brain_dir: Path) -> str | None:
    """Return brain folder UUID if transcript matches <brain>/<id>/.system_generated/logs/transcript.jsonl."""
    resolved_tx = transcript_path.resolve()
    resolved_brain = brain_dir.resolve()
    if (
        resolved_tx.name == "transcript.jsonl"
        and resolved_tx.parent.name == "logs"
        and resolved_tx.parent.parent.name == ".system_generated"
        and resolved_tx.parent.parent.parent.parent == resolved_brain
    ):
        return resolved_tx.parent.parent.parent.name
    return None


def _is_step_int(value: object) -> bool:
    """Return True if value is an int (excluding bool)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _in_step_range(
    step_index: object,
    start_step: int | None,
    end_step: int | None,
) -> bool:
    """Return True if step_index lies within [start_step, end_step] when bounds are active."""
    if start_step is None and end_step is None:
        return True
    if not _is_step_int(step_index):
        return False
    if start_step is not None and step_index < start_step:
        return False
    if end_step is not None and step_index > end_step:
        return False
    return True


def _extract_generic_conv_id(record: dict[str, object]) -> str | None:
    """Extract a child conversationId from a GENERIC record if present."""
    if record.get("type") != "GENERIC":
        return None
    content = record.get("content")
    payload: object = None
    if isinstance(content, dict):
        payload = content
    elif isinstance(content, str):
        stripped = content.strip()
        if not stripped.startswith("{"):
            return None
        try:
            payload = json.loads(stripped)
        except (json.JSONDecodeError, RecursionError):
            return None
    if isinstance(payload, dict):
        conv_id = payload.get("conversationId")
        if isinstance(conv_id, str) and conv_id.strip():
            return conv_id.strip()
    return None


def _parse_timestamp(value: object) -> datetime | None:
    """Parse an ISO-8601 timestamp string into a UTC-aware datetime, or None."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _compute_wall_clock_minutes(timestamps: list[datetime]) -> float:
    """Compute elapsed wall-clock minutes from earliest to latest timestamp."""
    if len(timestamps) < 2:
        return 0.0
    delta_seconds = (max(timestamps) - min(timestamps)).total_seconds()
    if delta_seconds <= 0:
        return 0.0
    return round(delta_seconds / 60.0, 1)


def _is_fix_implementer(type_name: str, role: str) -> bool:
    """Return True if a child dispatch represents a fix-implementer rework run."""
    type_lower = type_name.strip().lower()
    role_lower = role.strip().lower()
    if type_lower in ("fix-implementer", "fix_implementer") or "fix-implementer" in type_lower:
        return True
    if any(excluded in type_lower for excluded in _NON_FIX_ROLE_KEYWORDS):
        return False
    is_implementer_like = (
        "implementer" in type_lower
        or "implementer" in role_lower
        or "worker" in role_lower
    )
    if not is_implementer_like:
        return False
    return bool(
        _FIX_KEYWORD_PATTERN.search(role_lower)
        or _FIX_KEYWORD_PATTERN.search(type_lower)
    )


def _extract_anchored_verdict(text: str) -> str | None:
    """Match an anchored VERDICT: or STATUS: non-pass line in text."""
    match = _VERDICT_PATTERN.search(text)
    if match:
        return match.group(1).upper()
    return None


def _extract_send_message_verdict(tool_calls: object) -> tuple[bool, str | None]:
    """Return (has_explicit_verdict, non_pass_verdict) from send_message tool_calls."""
    if not isinstance(tool_calls, list):
        return False, None
    saw_explicit = False
    for call in tool_calls:
        if not isinstance(call, dict) or call.get("name") != "send_message":
            continue
        args = call.get("args")
        if not isinstance(args, dict):
            continue
        message = args.get("Message")
        if isinstance(message, str):
            verdict = _extract_anchored_verdict(message)
            if verdict is not None:
                return True, verdict
            if _PASS_VERDICT_PATTERN.search(message):
                saw_explicit = True
    return saw_explicit, None


def _extract_child_verdict(records: list[dict[str, object]]) -> str | None:
    """Extract the first anchored non-pass verdict from child send_message or final content."""
    final_content: str | None = None
    saw_explicit_send_message = False
    for record in records:
        if record.get("type") != "PLANNER_RESPONSE":
            continue
        has_verdict, verdict = _extract_send_message_verdict(record.get("tool_calls"))
        if verdict is not None:
            return verdict
        if has_verdict:
            saw_explicit_send_message = True
        content = record.get("content")
        if isinstance(content, str) and content.strip():
            final_content = content

    if saw_explicit_send_message:
        return None
    if final_content is not None:
        return _extract_anchored_verdict(final_content)
    return None


def _matches_story_mention(text: str, story_id: str) -> bool:
    """Return True if user text mentions #<story_id> or story <story_id>."""
    pattern = re.compile(
        rf"(?:(?<!\w)#|\bstory\s+){re.escape(story_id)}(?!\w)",
        re.IGNORECASE,
    )
    return bool(pattern.search(text))


@dataclass
class _SubagentDispatch:
    """A paired or unpaired invoke_subagent dispatch from a PLANNER_RESPONSE."""

    type_name: str
    role: str
    conv_id: str | None
    step_index: object
    generic_timestamp: datetime | None


def _extract_invoke_calls(tool_calls: object) -> list[tuple[str, str]]:
    """Extract (TypeName, Role) pairs from invoke_subagent tool_calls."""
    if not isinstance(tool_calls, list):
        return []
    invokes: list[tuple[str, str]] = []
    for call in tool_calls:
        if not isinstance(call, dict) or call.get("name") != "invoke_subagent":
            continue
        args = call.get("args")
        if not isinstance(args, dict):
            args = {}
        type_name = str(args.get("TypeName") or "").strip()
        role = str(args.get("Role") or "").strip()
        invokes.append((type_name, role))
    return invokes


def _is_generic_step_allowed(
    candidate: dict[str, object],
    start_step: int | None,
    end_step: int | None,
) -> bool:
    """Return True if a GENERIC record falls within the root slice or immediate next step."""
    gen_step = candidate.get("step_index")
    if _in_step_range(gen_step, start_step, end_step):
        return True
    return (
        end_step is not None
        and _is_step_int(gen_step)
        and gen_step == end_step + 1
    )


def _collect_paired_generics(
    records: list[dict[str, object]],
    planner_idx: int,
    max_count: int,
    start_step: int | None,
    end_step: int | None,
    is_root: bool,
) -> list[tuple[str, datetime | None]]:
    """Collect up to max_count following GENERIC child conversation IDs."""
    slicing = is_root and (start_step is not None or end_step is not None)
    paired_generics: list[tuple[str, datetime | None]] = []
    for idx in range(planner_idx + 1, len(records)):
        candidate = records[idx]
        rec_type = candidate.get("type")
        if rec_type in ("PLANNER_RESPONSE", "USER_INPUT"):
            break
        if rec_type != "GENERIC":
            continue
        conv_id = _extract_generic_conv_id(candidate)
        if conv_id is None:
            continue
        if slicing and not _is_generic_step_allowed(candidate, start_step, end_step):
            continue
        paired_generics.append((conv_id, _parse_timestamp(candidate.get("created_at"))))
        if len(paired_generics) >= max_count:
            break
    return paired_generics


def _pair_subagent_calls(
    records: list[dict[str, object]],
    planner_idx: int,
    start_step: int | None,
    end_step: int | None,
    is_root: bool,
) -> list[_SubagentDispatch]:
    """Pair invoke_subagent calls in records[planner_idx] with following GENERIC results."""
    planner_rec = records[planner_idx]
    invokes = _extract_invoke_calls(planner_rec.get("tool_calls"))
    if not invokes:
        return []

    paired_generics = _collect_paired_generics(
        records=records,
        planner_idx=planner_idx,
        max_count=len(invokes),
        start_step=start_step,
        end_step=end_step,
        is_root=is_root,
    )
    planner_step = planner_rec.get("step_index")
    dispatches: list[_SubagentDispatch] = []
    for idx, (type_name, role) in enumerate(invokes):
        conv_id, gen_ts = (
            paired_generics[idx] if idx < len(paired_generics) else (None, None)
        )
        dispatches.append(
            _SubagentDispatch(
                type_name=type_name,
                role=role,
                conv_id=conv_id,
                step_index=planner_step,
                generic_timestamp=gen_ts,
            )
        )
    return dispatches


@dataclass
class _CollectionState:
    """Mutable accumulator across root and recursive child transcripts."""

    brain_dir: Path
    recover: bool
    warnings: list[str] | None
    visited: set[str] = field(default_factory=set)
    fresh_input_tokens: int = 0
    cache_read_tokens: int = 0
    output_tokens: int = 0
    model_calls: int = 0
    child_dispatches: int = 0
    fix_implementer_dispatches: int = 0
    root_coordinator_input_tokens: int = 0
    story_coordinator_input_tokens: int = 0
    has_story_coordinator: bool = False
    rework_input_tokens: int = 0
    verdict_counts: dict[str, int] = field(
        default_factory=lambda: {kind: 0 for kind in VERDICT_KINDS}
    )
    verdict_events: list[VerdictEvent] = field(default_factory=list)
    agent_model_map: dict[tuple[str, str, str], AgentModelStats] = field(
        default_factory=dict
    )
    missing_child_transcripts: list[str] = field(default_factory=list)
    malformed_diagnostics: list[MalformedDiagnostic] = field(default_factory=list)
    timestamps: list[datetime] = field(default_factory=list)

    def add_warning(self, message: str) -> None:
        if self.warnings is not None:
            self.warnings.append(to_ascii(message))


@dataclass
class _TranscriptUsage:
    """Per-transcript token summary for one agent invocation."""

    total_input_tokens: int = 0
    output_tokens: int = 0
    primary_model: str = "unknown"


def _collect_timestamps(
    records: list[dict[str, object]],
    indices: list[int],
    state: _CollectionState,
) -> None:
    """Append parsed created_at timestamps from records[indices] to state."""
    for idx in indices:
        ts = _parse_timestamp(records[idx].get("created_at"))
        if ts is not None:
            state.timestamps.append(ts)


def _record_agent_model_stats(
    state: _CollectionState,
    seen_keys: set[tuple[str, str, str]],
    *,
    agent_type: str,
    model: str,
    effort: str,
    fresh: int,
    cache_read: int,
    out_tok: int,
    is_thinking: bool,
) -> None:
    """Accumulate per-(agent_type, model, effort) call and token counters."""
    key = (agent_type, model, effort)
    stats = state.agent_model_map.get(key)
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
        state.agent_model_map[key] = stats

    if key not in seen_keys:
        stats.dispatches += 1
        seen_keys.add(key)
    stats.model_calls += 1
    stats.fresh_input_tokens += fresh
    stats.cache_read_tokens += cache_read
    stats.total_input_tokens += fresh + cache_read
    stats.output_tokens += out_tok
    if is_thinking:
        stats.thinking_calls += 1


def _select_primary_model(model_weights: dict[str, tuple[int, int]]) -> str:
    """Return the model with the most calls (breaking ties by tokens, then name)."""
    if not model_weights:
        return "unknown"
    return max(
        model_weights.items(),
        key=lambda item: (item[1][0], item[1][1], item[0]),
    )[0]


def _parse_nonneg_int(value: object, field_name: str, path: Path) -> int:
    """Parse an optional non-negative int token field, rejecting bool/non-int/negative."""
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InputError(
            f"Invalid {field_name} in {to_ascii(path)}: expected non-negative integer, "
            f"got {to_ascii(value)!r}"
        )
    return value


def _consume_planner_records(
    records: list[dict[str, object]],
    indices: list[int],
    agent_type: str,
    state: _CollectionState,
    source_path: Path,
) -> _TranscriptUsage:
    """Aggregate PLANNER_RESPONSE token, call, and AgentModelStats metrics."""
    seen_keys: set[tuple[str, str, str]] = set()
    model_weights: dict[str, tuple[int, int]] = {}
    transcript_input = 0
    transcript_output = 0

    for idx in indices:
        record = records[idx]
        if record.get("type") != "PLANNER_RESPONSE":
            continue
        model = str(record.get("model") or "unknown")
        effort = parse_reasoning_effort(model)
        fresh = _parse_nonneg_int(record.get("input_tokens"), "input_tokens", source_path)
        cache_read = _parse_nonneg_int(
            record.get("cache_read_tokens"), "cache_read_tokens", source_path
        )
        total_in = fresh + cache_read
        out_tok = _parse_nonneg_int(
            record.get("output_tokens"), "output_tokens", source_path
        )
        thinking = record.get("thinking")
        is_thinking = isinstance(thinking, str) and bool(thinking.strip())

        state.fresh_input_tokens += fresh
        state.cache_read_tokens += cache_read
        state.output_tokens += out_tok
        state.model_calls += 1
        transcript_input += total_in
        transcript_output += out_tok

        _record_agent_model_stats(
            state,
            seen_keys,
            agent_type=agent_type,
            model=model,
            effort=effort,
            fresh=fresh,
            cache_read=cache_read,
            out_tok=out_tok,
            is_thinking=is_thinking,
        )

        prev_calls, prev_tokens = model_weights.get(model, (0, 0))
        model_weights[model] = (prev_calls + 1, prev_tokens + total_in + out_tok)

    return _TranscriptUsage(
        total_input_tokens=transcript_input,
        output_tokens=transcript_output,
        primary_model=_select_primary_model(model_weights),
    )


def _is_safe_conv_id(brain_dir: Path, conv_id: str) -> bool:
    """Return True if conv_id is a single safe relative segment inside brain_dir."""
    if not conv_id or "/" in conv_id or "\\" in conv_id:
        return False
    if conv_id in (".", "..") or Path(conv_id).is_absolute():
        return False
    resolved_brain = brain_dir.resolve()
    resolved_conv = (resolved_brain / conv_id).resolve()
    return resolved_conv != resolved_brain and resolved_conv.is_relative_to(
        resolved_brain
    )


def _child_transcript_path(brain_dir: Path, conv_id: str) -> Path:
    """Return canonical transcript path for a child conversation UUID."""
    return brain_dir / conv_id / ".system_generated" / "logs" / "transcript.jsonl"


def _process_dispatches(
    records: list[dict[str, object]],
    indices: list[int],
    depth: int,
    start_step: int | None,
    end_step: int | None,
    is_root: bool,
    state: _CollectionState,
) -> None:
    """Process invoke_subagent dispatches in records[indices] and recurse into children."""
    for idx in indices:
        if records[idx].get("type") != "PLANNER_RESPONSE":
            continue
        dispatches = _pair_subagent_calls(records, idx, start_step, end_step, is_root)
        for dispatch in dispatches:
            if dispatch.generic_timestamp is not None:
                state.timestamps.append(dispatch.generic_timestamp)
            if dispatch.conv_id is None:
                step_label = (
                    dispatch.step_index
                    if dispatch.step_index is not None
                    else "unknown"
                )
                unpaired_id = f"unpaired:{step_label}"
                state.child_dispatches += 1
                state.missing_child_transcripts.append(unpaired_id)
                state.add_warning(
                    f"Unpaired invoke_subagent at step {step_label}: {unpaired_id}"
                )
                continue

            if dispatch.conv_id in state.visited:
                continue
            if depth >= MAX_HOPS:
                continue

            state.visited.add(dispatch.conv_id)
            state.child_dispatches += 1
            is_story_coordinator = dispatch.type_name == _STORY_COORDINATOR_TYPE
            if is_story_coordinator:
                state.has_story_coordinator = True
            is_fix = _is_fix_implementer(dispatch.type_name, dispatch.role)
            if is_fix:
                state.fix_implementer_dispatches += 1

            if not _is_safe_conv_id(state.brain_dir, dispatch.conv_id):
                safe_id = to_ascii(dispatch.conv_id)
                state.missing_child_transcripts.append(safe_id)
                state.add_warning(
                    f"Invalid child conversationId {safe_id}: path traversal rejected"
                )
                continue

            child_path = _child_transcript_path(state.brain_dir, dispatch.conv_id)
            resolved_brain = state.brain_dir.resolve()
            if not child_path.resolve().is_relative_to(resolved_brain):
                safe_id = to_ascii(dispatch.conv_id)
                state.missing_child_transcripts.append(safe_id)
                state.add_warning(
                    f"Invalid child conversationId {safe_id}: path outside brain_dir"
                )
                continue
            if not child_path.exists():
                state.missing_child_transcripts.append(dispatch.conv_id)
                state.add_warning(
                    f"Missing child transcript {dispatch.conv_id}: {to_ascii(child_path)}"
                )
                continue

            _traverse_child(
                conv_id=dispatch.conv_id,
                child_path=child_path,
                agent_type=dispatch.type_name or dispatch.role or "unknown",
                is_fix=is_fix,
                is_story_coordinator=is_story_coordinator,
                depth=depth + 1,
                state=state,
            )


def _traverse_child(
    conv_id: str,
    child_path: Path,
    agent_type: str,
    is_fix: bool,
    is_story_coordinator: bool,
    depth: int,
    state: _CollectionState,
) -> None:
    """Read and aggregate one child transcript and recurse into its subagents."""
    records, diags = read_jsonl(child_path, recover=state.recover)
    state.malformed_diagnostics.extend(diags)

    all_indices = list(range(len(records)))
    _collect_timestamps(records, all_indices, state)
    usage = _consume_planner_records(
        records, all_indices, agent_type, state, child_path
    )

    if is_story_coordinator:
        state.story_coordinator_input_tokens += usage.total_input_tokens
    if is_fix:
        state.rework_input_tokens += usage.total_input_tokens

    verdict = _extract_child_verdict(records)
    if verdict is not None:
        state.verdict_counts[verdict] += 1
        state.verdict_events.append(
            VerdictEvent(
                verdict=verdict,
                agent_id=conv_id,
                agent_type=agent_type,
                model=usage.primary_model,
                reasoning_effort=parse_reasoning_effort(usage.primary_model),
                total_input_tokens=usage.total_input_tokens,
                output_tokens=usage.output_tokens,
            )
        )

    _process_dispatches(
        records=records,
        indices=all_indices,
        depth=depth,
        start_step=None,
        end_step=None,
        is_root=False,
        state=state,
    )


def _count_owner_turns(
    records: list[dict[str, object]],
    indices: list[int],
    explicit_story_id: str | None,
    is_sliced: bool,
) -> int:
    """Count USER_EXPLICIT turns in root slice matching story rules."""
    count = 0
    for idx in indices:
        record = records[idx]
        if record.get("type") != "USER_INPUT":
            continue
        if record.get("source") != "USER_EXPLICIT":
            continue
        if not is_sliced and explicit_story_id is not None:
            content = record.get("content")
            if not isinstance(content, str) or not _matches_story_mention(
                content, explicit_story_id
            ):
                continue
        count += 1
    return count


def _build_story_metrics(
    state: _CollectionState,
    resolved_story_id: str,
    runner_id: str,
    owner_turns: int,
) -> StoryMetrics:
    """Assemble the final StoryMetrics record from collected state."""
    total_input = state.fresh_input_tokens + state.cache_read_tokens
    mode = "running-a-sprint" if state.has_story_coordinator else "direct"
    coord_tokens = (
        state.story_coordinator_input_tokens
        if mode == "running-a-sprint"
        else state.root_coordinator_input_tokens
    )
    by_agent_model = sorted(
        state.agent_model_map.values(),
        key=lambda item: (item.agent_type, item.model, item.reasoning_effort),
    )

    return StoryMetrics(
        story_id=resolved_story_id,
        harness="antigravity",
        mode=mode,
        runners=1,
        runner_ids=[runner_id],
        child_dispatches=state.child_dispatches,
        model_calls=state.model_calls,
        fresh_input_tokens=state.fresh_input_tokens,
        cache_write_tokens=0,
        cache_read_tokens=state.cache_read_tokens,
        total_input_tokens=total_input,
        output_tokens=state.output_tokens,
        coordinator_share_pct=safe_pct(coord_tokens, total_input),
        fix_implementer_dispatches=state.fix_implementer_dispatches,
        not_pass_verdicts=sum(state.verdict_counts.values()),
        verdict_counts=state.verdict_counts,
        verdict_events=state.verdict_events,
        rework_token_share_pct=safe_pct(state.rework_input_tokens, total_input),
        owner_turns_mentioning_story=owner_turns,
        wall_clock_minutes=_compute_wall_clock_minutes(state.timestamps),
        by_agent_model=by_agent_model,
        missing_child_transcripts=state.missing_child_transcripts,
        malformed_lines=len(state.malformed_diagnostics),
        malformed_diagnostics=state.malformed_diagnostics,
    )


def collect_antigravity(
    transcript_path: Path,
    brain_dir: Path,
    story_id: str | None = None,
    start_step: int | None = None,
    end_step: int | None = None,
    recover: bool = False,
    warnings: list[str] | None = None,
) -> list[StoryMetrics]:
    """Collect per-story metrics from an Antigravity root transcript and brain directory."""
    transcript_path = Path(transcript_path)
    brain_dir = Path(brain_dir)

    if not brain_dir.exists() or not brain_dir.is_dir():
        raise InputError(
            f"Brain directory does not exist or is not a directory: {to_ascii(brain_dir)}"
        )
    if start_step is not None and end_step is not None and start_step > end_step:
        raise InputError(
            f"Invalid step range: start_step ({start_step}) exceeds end_step ({end_step})"
        )

    root_records, root_diags = read_jsonl(transcript_path, recover=recover)

    is_sliced = start_step is not None or end_step is not None
    filtered_indices = [
        idx
        for idx, rec in enumerate(root_records)
        if _in_step_range(rec.get("step_index"), start_step, end_step)
    ]
    if is_sliced and not filtered_indices:
        raise InputError(
            f"Empty step slice [{start_step}, {end_step}] in {to_ascii(transcript_path)}"
        )

    folder_id = _resolve_root_folder_id(transcript_path, brain_dir)
    explicit_story = story_id.strip() if isinstance(story_id, str) and story_id.strip() else None
    resolved_story_id = explicit_story if explicit_story is not None else (folder_id or "session")
    runner_id = folder_id or "session"

    state = _CollectionState(
        brain_dir=brain_dir,
        recover=recover,
        warnings=warnings,
    )
    if folder_id is not None:
        state.visited.add(folder_id)
    state.malformed_diagnostics.extend(root_diags)

    _collect_timestamps(root_records, filtered_indices, state)
    root_usage = _consume_planner_records(
        root_records,
        filtered_indices,
        "coordinator",
        state,
        transcript_path,
    )
    state.root_coordinator_input_tokens = root_usage.total_input_tokens

    _process_dispatches(
        records=root_records,
        indices=filtered_indices,
        depth=0,
        start_step=start_step,
        end_step=end_step,
        is_root=True,
        state=state,
    )

    owner_turns = _count_owner_turns(
        root_records,
        filtered_indices,
        explicit_story,
        is_sliced,
    )

    return [
        _build_story_metrics(
            state=state,
            resolved_story_id=resolved_story_id,
            runner_id=runner_id,
            owner_turns=owner_turns,
        )
    ]
