"""Grader registry and deterministic/LLM evaluation engine for canonical eval traces."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any

from .contracts import (
    REGEX_FLAG_MAP,
    CanonicalTrace,
    GraderResult,
    GraderSpec,
    ToolInvocation,
)
from .judges import JudgeBackend, JudgeVote

GraderFn = Callable[[GraderSpec, CanonicalTrace, JudgeBackend | None], GraderResult]

_LLM_VOTE_COUNT = 3
_LLM_MAJORITY_THRESHOLD = 2

_GRADERS: dict[str, GraderFn] = {}


def _build_result(
    grader: GraderSpec,
    *,
    passed: bool | None,
    details: str,
    skipped: bool = False,
    votes: tuple[bool, ...] = (),
) -> GraderResult:
    """Build a GraderResult populated with the grader's identifying metadata."""
    return GraderResult(
        name=grader.name,
        grader_type=grader.grader_type,
        passed=passed,
        skipped=skipped,
        details=details,
        votes=votes,
    )


def _skip_char_class(pattern: str, open_bracket: int) -> int:
    """Return index immediately after a character class starting at open_bracket."""
    idx = open_bracket + 1
    length = len(pattern)
    if idx < length and pattern[idx] == "^":
        idx += 1
    if idx < length and pattern[idx] == "]":
        idx += 1
    while idx < length:
        ch = pattern[idx]
        if ch == "\\" and idx + 1 < length:
            idx += 2
            continue
        if ch == "]":
            return idx + 1
        idx += 1
    raise re.error("unterminated character set", pattern, open_bracket)


def _skip_verbose_comment(pattern: str, hash_idx: int) -> int:
    """Return index immediately after a re.VERBOSE '#' comment line."""
    newline_idx = pattern.find("\n", hash_idx + 1)
    return len(pattern) if newline_idx == -1 else newline_idx + 1


def _find_matching_paren(pattern: str, open_paren: int, flags: int) -> int:
    """Return index of the closing ')' matching '(' at open_paren."""
    depth = 1
    idx = open_paren + 1
    length = len(pattern)
    is_verbose = bool(flags & re.VERBOSE)
    while idx < length:
        ch = pattern[idx]
        if ch == "\\" and idx + 1 < length:
            idx += 2
            continue
        if ch == "[":
            idx = _skip_char_class(pattern, idx)
            continue
        if is_verbose and ch == "#":
            idx = _skip_verbose_comment(pattern, idx)
            continue
        if ch == "(":
            if pattern.startswith("(?#", idx):
                comment_end = pattern.find(")", idx + 3)
                if comment_end == -1:
                    raise re.error("unterminated comment", pattern, idx)
                idx = comment_end + 1
                continue
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return idx
        idx += 1
    raise re.error("missing ), unterminated subpattern", pattern, open_paren)


class _VariableLookbehindPattern:
    """Compiled regex wrapper supporting JavaScript-style variable-width lookbehinds."""

    def __init__(
        self,
        outer: re.Pattern[str],
        checks: tuple[tuple[int, bool, re.Pattern[str] | _VariableLookbehindPattern], ...],
    ) -> None:
        self._outer = outer
        self._checks = checks

    def search(self, subject: str) -> re.Match[str] | None:
        """Search subject for the first match whose captured lookbehinds hold."""
        pos = 0
        limit = len(subject)
        while pos <= limit:
            match = self._outer.search(subject, pos)
            if match is None:
                return None
            if self._lookbehinds_hold(subject, match):
                return match
            pos = match.start() + 1
        return None

    def _lookbehinds_hold(self, subject: str, match: re.Match[str]) -> bool:
        for group_idx, is_positive, inner_pattern in self._checks:
            start_idx = match.start(group_idx)
            if start_idx == -1:
                continue
            matched = inner_pattern.search(subject[:start_idx]) is not None
            if matched != is_positive:
                return False
        return True


def _compile_with_variable_lookbehinds(
    pattern: str,
    flags: int,
) -> re.Pattern[str] | _VariableLookbehindPattern:
    """Compile pattern, rewriting variable-width lookbehinds when Python re rejects them."""
    try:
        return re.compile(pattern, flags)
    except re.error as exc:
        if "look-behind requires fixed-width pattern" not in str(exc):
            raise

    out_parts: list[str] = []
    checks: list[tuple[int, bool, re.Pattern[str] | _VariableLookbehindPattern]] = []
    group_idx = 0
    idx = 0
    length = len(pattern)
    is_verbose = bool(flags & re.VERBOSE)

    while idx < length:
        ch = pattern[idx]
        if ch == "\\":
            step = 2 if idx + 1 < length else 1
            out_parts.append(pattern[idx : idx + step])
            idx += step
            continue
        if ch == "[":
            end_idx = _skip_char_class(pattern, idx)
            out_parts.append(pattern[idx:end_idx])
            idx = end_idx
            continue
        if is_verbose and ch == "#":
            end_idx = _skip_verbose_comment(pattern, idx)
            out_parts.append(pattern[idx:end_idx])
            idx = end_idx
            continue
        if ch != "(":
            out_parts.append(ch)
            idx += 1
            continue

        if pattern.startswith("(?#", idx):
            comment_end = pattern.find(")", idx + 3)
            if comment_end == -1:
                raise re.error("unterminated comment", pattern, idx)
            out_parts.append(pattern[idx : comment_end + 1])
            idx = comment_end + 1
            continue

        if pattern.startswith("(?<=", idx) or pattern.startswith("(?<!", idx):
            is_positive = pattern.startswith("(?<=", idx)
            close_idx = _find_matching_paren(pattern, idx, flags)
            lb_full = pattern[idx : close_idx + 1]
            inner = pattern[idx + 4 : close_idx]
            try:
                lb_compiled = re.compile(lb_full, flags)
            except re.error as lb_exc:
                if "look-behind requires fixed-width pattern" not in str(lb_exc):
                    raise
                group_idx += 1
                wrapped_inner = (
                    f"(?:{inner}\n)\\Z" if is_verbose else f"(?:{inner})\\Z"
                )
                inner_compiled = _compile_with_variable_lookbehinds(wrapped_inner, flags)
                checks.append((group_idx, is_positive, inner_compiled))
                out_parts.append("()")
            else:
                group_idx += lb_compiled.groups
                out_parts.append(lb_full)
            idx = close_idx + 1
            continue

        if pattern.startswith("(?(", idx):
            cond_end = pattern.find(")", idx + 3)
            if cond_end == -1:
                raise re.error("missing ), unterminated conditional", pattern, idx)
            out_parts.append(pattern[idx : cond_end + 1])
            idx = cond_end + 1
            continue

        if idx + 1 < length and pattern[idx + 1] == "?":
            if pattern.startswith("(?P<", idx):
                group_idx += 1
            out_parts.append("(?")
            idx += 2
            continue

        group_idx += 1
        out_parts.append("(")
        idx += 1

    outer_compiled = re.compile("".join(out_parts), flags)
    return _VariableLookbehindPattern(outer_compiled, tuple(checks))


_CompiledPattern = re.Pattern[str] | _VariableLookbehindPattern


def _compile_optional_pattern(
    raw_pattern: Any,
    flags: int = 0,
) -> tuple[_CompiledPattern | None, str | None]:
    """Compile an optional regex pattern, returning (compiled, error_message)."""
    if raw_pattern is None:
        return None, None
    try:
        return _compile_with_variable_lookbehinds(str(raw_pattern), flags), None
    except re.error as exc:
        return None, f"regex compile error: {exc}"


def _invocation_matches(
    invocation: ToolInvocation,
    tool: str,
    input_pattern: _CompiledPattern | None,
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
        return _build_result(grader, passed=False, details=compile_error)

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
    return _build_result(
        grader,
        passed=passed,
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
        return _build_result(
            grader,
            passed=False,
            details="invalid tool_order config: 'before' and 'after' must be mappings",
        )

    before_idx, before_err = _find_first_match_index(trace.tool_invocations, before_entry)
    if before_err is not None:
        return _build_result(grader, passed=False, details=before_err)

    after_idx, after_err = _find_first_match_index(trace.tool_invocations, after_entry)
    if after_err is not None:
        return _build_result(grader, passed=False, details=after_err)

    passed = before_idx is not None and after_idx is not None and before_idx < after_idx
    return _build_result(
        grader,
        passed=passed,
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
        flag_val = REGEX_FLAG_MAP.get(ch)
        if flag_val is None:
            return 0, f"unsupported regex flag: {ch!r}"
        compiled_flags |= flag_val
    return compiled_flags, None


def _compile_regex_from_config(
    config: dict[str, Any],
) -> tuple[_CompiledPattern | None, str | None]:
    """Validate and compile pattern and flags from a regex grader config."""
    compiled_flags, flag_error = _parse_regex_flags(config.get("flags"))
    if flag_error is not None:
        return None, flag_error

    raw_pattern = config.get("pattern")
    if raw_pattern is None:
        return None, "missing regex pattern"

    pattern, compile_error = _compile_optional_pattern(raw_pattern, compiled_flags)
    if compile_error is not None or pattern is None:
        return None, compile_error or "regex compile error"
    return pattern, None


def _evaluate_regex(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None,
) -> GraderResult:
    """Evaluate a regex grader against final message, full trace, or snapshot file."""
    del judge
    subject, subject_error = _extract_regex_subject(grader.config.get("target"), trace)
    if subject_error is not None or subject is None:
        return _build_result(
            grader,
            passed=False,
            details=subject_error or "missing regex subject",
        )

    pattern, pattern_error = _compile_regex_from_config(grader.config)
    if pattern_error is not None or pattern is None:
        return _build_result(
            grader,
            passed=False,
            details=pattern_error or "regex compile error",
        )

    matched = pattern.search(subject) is not None
    match_mode = grader.config.get("match", "contains")
    if match_mode == "contains":
        passed = matched
    elif match_mode in ("not_contains", "absent"):
        passed = not matched
    else:
        return _build_result(
            grader,
            passed=False,
            details=f"unsupported regex match mode: {match_mode!r}",
        )

    return _build_result(
        grader,
        passed=passed,
        details=f"match_mode={match_mode}, matched={matched}",
    )


def _evaluate_llm(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None,
) -> GraderResult:
    """Evaluate an llm grader via 3-vote majority using the configured judge."""
    raw_focus = grader.config.get("focus")
    focus = "last_message" if raw_focus is None else raw_focus
    if focus == "last_message":
        subject = trace.assistant_final_message
    elif focus == "trace":
        subject = trace.full_trace_text
    else:
        return _build_result(
            grader,
            passed=False,
            details=f"unsupported llm focus: {focus!r}",
        )

    if judge is None:
        return _build_result(
            grader,
            passed=None,
            skipped=True,
            details="skipped: no llm judge configured",
        )

    vote_records: list[JudgeVote] = [
        judge.vote(grader.body, subject) for _ in range(_LLM_VOTE_COUNT)
    ]
    votes = tuple(record.passed for record in vote_records)
    pass_count = sum(1 for vote in votes if vote)
    passed = pass_count >= _LLM_MAJORITY_THRESHOLD
    errors = [record.error for record in vote_records if record.error]
    details = f"{pass_count}/{_LLM_VOTE_COUNT} judge votes passed"
    if errors:
        details = f"{details}; errors: {'; '.join(errors)}"

    return _build_result(
        grader,
        passed=passed,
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
        return _build_result(
            grader,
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
