"""Grader registry and deterministic/LLM evaluation engine for canonical eval traces."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any

from .contracts import CanonicalTrace, GraderResult, GraderSpec, ToolInvocation
from .judges import JudgeBackend, JudgeVote

GraderFn = Callable[[GraderSpec, CanonicalTrace, JudgeBackend | None], GraderResult]

_LLM_VOTE_COUNT = 3
_LLM_MAJORITY_THRESHOLD = 2
_REGEX_FLAG_MAP: dict[str, int] = {
    "i": re.IGNORECASE,
    "m": re.MULTILINE,
    "s": re.DOTALL,
    "x": re.VERBOSE,
}

_GRADERS: dict[str, GraderFn] = {}


def _compile_optional_pattern(
    raw_pattern: Any,
    flags: int = 0,
) -> tuple[re.Pattern[str] | None, str | None]:
    """Compile an optional regex pattern, returning (compiled, error_message)."""
    if raw_pattern is None:
        return None, None
    try:
        return re.compile(str(raw_pattern), flags), None
    except re.error as exc:
        return None, f"regex compile error: {exc}"


def _invocation_matches(
    invocation: ToolInvocation,
    tool: str,
    input_pattern: re.Pattern[str] | None,
) -> bool:
    """Return True when invocation matches tool name and optional compact JSON regex."""
    if invocation.tool != tool:
        return False
    if input_pattern is None:
        return True
    serialized_input = json.dumps(invocation.input, separators=(",", ":"))
    return input_pattern.search(serialized_input) is not None


def _evaluate_tool_used(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None,
) -> GraderResult:
    """Evaluate a tool_used grader against trace tool invocations."""
    del judge
    tool = str(grader.config.get("tool", ""))
    pattern, compile_error = _compile_optional_pattern(grader.config.get("input_match"))
    if compile_error is not None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=compile_error,
        )

    raw_min = grader.config.get("min")
    min_count = 1 if raw_min is None else int(raw_min)
    raw_max = grader.config.get("max")
    max_count = int(raw_max) if raw_max is not None else None

    match_count = sum(
        1
        for inv in trace.tool_invocations
        if _invocation_matches(inv, tool, pattern)
    )
    passed = match_count >= min_count and (max_count is None or match_count <= max_count)
    max_label = str(max_count) if max_count is not None else "unbounded"
    return GraderResult(
        name=grader.name,
        grader_type=grader.grader_type,
        passed=passed,
        skipped=False,
        details=f"matched {match_count} {tool} invocation(s) (min={min_count}, max={max_label})",
    )


def _find_first_match_index(
    invocations: Sequence[ToolInvocation],
    entry: dict[str, Any],
) -> tuple[int | None, str | None]:
    """Return the first index matching a tool_order endpoint or a compile error."""
    tool = str(entry.get("tool", ""))
    pattern, compile_error = _compile_optional_pattern(entry.get("input_match"))
    if compile_error is not None:
        return None, compile_error
    for idx, inv in enumerate(invocations):
        if _invocation_matches(inv, tool, pattern):
            return idx, None
    return None, None


def _evaluate_tool_order(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None,
) -> GraderResult:
    """Evaluate a tool_order grader checking first before precedes first after."""
    del judge
    before_entry = grader.config.get("before")
    after_entry = grader.config.get("after")
    if not isinstance(before_entry, dict) or not isinstance(after_entry, dict):
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details="invalid tool_order config: 'before' and 'after' must be mappings",
        )

    before_idx, before_err = _find_first_match_index(trace.tool_invocations, before_entry)
    if before_err is not None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=before_err,
        )

    after_idx, after_err = _find_first_match_index(trace.tool_invocations, after_entry)
    if after_err is not None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=after_err,
        )

    passed = before_idx is not None and after_idx is not None and before_idx < after_idx
    return GraderResult(
        name=grader.name,
        grader_type=grader.grader_type,
        passed=passed,
        skipped=False,
        details=f"before_idx={before_idx}, after_idx={after_idx}",
    )


def _extract_regex_subject(target: Any, trace: CanonicalTrace) -> tuple[str | None, str | None]:
    """Extract target text for a regex grader, returning (subject, error_details)."""
    if target == "last_message":
        return trace.assistant_final_message, None
    if target == "trace":
        return trace.full_trace_text, None
    if isinstance(target, dict) and target.get("source") == "file":
        rel_path = target.get("path")
        if not isinstance(rel_path, str) or not rel_path:
            return None, f"invalid file target path: {rel_path!r}"
        snapshot = trace.workspace_snapshot
        if not isinstance(snapshot, dict):
            return None, f"workspace snapshot missing for file target {rel_path!r}"
        files = snapshot.get("files")
        if not isinstance(files, dict) or rel_path not in files:
            return None, f"file {rel_path!r} absent from workspace snapshot"
        return files[rel_path], None
    return None, f"unsupported regex target: {target!r}"


def _parse_regex_flags(flags_raw: Any) -> tuple[int, str | None]:
    """Parse string regex flags into a Python re bitmask or return an error."""
    if flags_raw is None:
        return 0, None
    if not isinstance(flags_raw, str):
        return 0, f"invalid regex flags: {flags_raw!r}"
    compiled_flags = 0
    for ch in flags_raw:
        flag_val = _REGEX_FLAG_MAP.get(ch)
        if flag_val is None:
            return 0, f"unsupported regex flag: {ch!r}"
        compiled_flags |= flag_val
    return compiled_flags, None


def _evaluate_regex(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None,
) -> GraderResult:
    """Evaluate a regex grader against final message, full trace, or snapshot file."""
    del judge
    subject, subject_error = _extract_regex_subject(grader.config.get("target"), trace)
    if subject_error is not None or subject is None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=subject_error or "missing regex subject",
        )

    compiled_flags, flag_error = _parse_regex_flags(grader.config.get("flags"))
    if flag_error is not None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=flag_error,
        )

    raw_pattern = grader.config.get("pattern")
    if raw_pattern is None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details="missing regex pattern",
        )

    pattern, compile_error = _compile_optional_pattern(raw_pattern, compiled_flags)
    if compile_error is not None or pattern is None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=compile_error or "regex compile error",
        )

    matched = pattern.search(subject) is not None
    match_mode = grader.config.get("match", "contains")
    if match_mode == "contains":
        passed = matched
    elif match_mode in ("not_contains", "absent"):
        passed = not matched
    else:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=f"unsupported regex match mode: {match_mode!r}",
        )

    return GraderResult(
        name=grader.name,
        grader_type=grader.grader_type,
        passed=passed,
        skipped=False,
        details=f"match_mode={match_mode}, matched={matched}",
    )


def _evaluate_llm(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None,
) -> GraderResult:
    """Evaluate an llm grader via 3-vote majority using the configured judge."""
    focus = grader.config.get("focus") or "last_message"
    if focus == "last_message":
        subject = trace.assistant_final_message
    elif focus == "trace":
        subject = trace.full_trace_text
    else:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=False,
            skipped=False,
            details=f"unsupported llm focus: {focus!r}",
        )

    if judge is None:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=None,
            skipped=True,
            details="skipped: no llm judge configured",
            votes=(),
        )

    vote_records: list[JudgeVote] = []
    for _ in range(_LLM_VOTE_COUNT):
        vote_records.append(judge.vote(grader.body, subject))

    votes = tuple(record.passed for record in vote_records)
    pass_count = sum(1 for vote in votes if vote)
    passed = pass_count >= _LLM_MAJORITY_THRESHOLD
    errors = [record.error for record in vote_records if record.error]
    details = f"{pass_count}/{_LLM_VOTE_COUNT} judge votes passed"
    if errors:
        details = f"{details}; errors: {'; '.join(errors)}"

    return GraderResult(
        name=grader.name,
        grader_type=grader.grader_type,
        passed=passed,
        skipped=False,
        details=details,
        votes=votes,
    )


def register_grader(grader_type: str, evaluator: GraderFn) -> None:
    """Register a grader evaluator function for grader_type."""
    if not isinstance(grader_type, str) or not grader_type.strip():
        raise ValueError("grader_type must be a non-empty string")
    if not callable(evaluator):
        raise TypeError("evaluator must be callable")
    _GRADERS[grader_type] = evaluator


def evaluate_grader(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None = None,
) -> GraderResult:
    """Evaluate a single grader specification against a canonical trace."""
    if grader.arm != "both" and grader.arm != trace.arm:
        return GraderResult(
            name=grader.name,
            grader_type=grader.grader_type,
            passed=None,
            skipped=True,
            details=f"skipped for arm {trace.arm}",
        )

    evaluator = _GRADERS.get(grader.grader_type)
    if evaluator is None:
        raise ValueError(f"unsupported grader type: {grader.grader_type!r}")
    return evaluator(grader, trace, judge)


def evaluate_all(
    graders: Sequence[GraderSpec],
    trace: CanonicalTrace,
    judge: JudgeBackend | None = None,
) -> tuple[GraderResult, ...]:
    """Evaluate all grader specifications against a canonical trace."""
    return tuple(evaluate_grader(grader, trace, judge=judge) for grader in graders)


register_grader("tool_used", _evaluate_tool_used)
register_grader("tool_order", _evaluate_tool_order)
register_grader("regex", _evaluate_regex)
register_grader("llm", _evaluate_llm)
