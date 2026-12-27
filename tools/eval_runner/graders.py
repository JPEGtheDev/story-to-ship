"""Grader registry and deterministic/LLM evaluation engine for canonical eval traces."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any

from .bash_checks import evaluate_bash_command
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


_INLINE_FLAG_RE = re.compile(r"\(\?([aiLmsux]*)(?:-([imsx]+))?([:)])")
_INLINE_FLAG_BITS = {
    "a": re.ASCII,
    "i": re.IGNORECASE,
    "L": re.LOCALE,
    "m": re.MULTILINE,
    "s": re.DOTALL,
    "u": re.UNICODE,
    "x": re.VERBOSE,
}
_LOOKBEHIND_PREFIXES = ("(?<=", "(?<!")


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


def _parse_flag_modifier(
    pattern: str,
    idx: int,
    flags: int,
) -> tuple[int, int, bool] | None:
    """Parse (?flags) or (?flags:...), returning (next_idx, new_flags, opens_scope)."""
    match = _INLINE_FLAG_RE.match(pattern, idx)
    if match is None:
        return None
    add_chars, remove_chars, terminator = match.groups()
    if terminator == ")" and (not add_chars or remove_chars):
        return None
    new_flags = flags
    for ch in add_chars:
        new_flags |= _INLINE_FLAG_BITS[ch]
    for ch in remove_chars or "":
        new_flags &= ~_INLINE_FLAG_BITS[ch]
    return match.end(), new_flags, terminator == ":"


def _step_paren_token(
    pattern: str,
    idx: int,
    flag_stack: list[int],
) -> tuple[int, str]:
    """Advance past an opening '(' regex construct, updating flag_stack."""
    if pattern.startswith("(?#", idx):
        comment_end = pattern.find(")", idx + 3)
        if comment_end == -1:
            raise re.error("unterminated comment", pattern, idx)
        return comment_end + 1, "atom"
    if pattern.startswith("(?(", idx):
        cond_end = pattern.find(")", idx + 3)
        if cond_end == -1:
            raise re.error("missing ), unterminated conditional", pattern, idx)
        flag_stack.append(flag_stack[-1])
        return cond_end + 1, "open"
    flag_mod = _parse_flag_modifier(pattern, idx, flag_stack[-1])
    if flag_mod is not None:
        next_idx, new_flags, opens_scope = flag_mod
        if opens_scope:
            flag_stack.append(new_flags)
            return next_idx, "open"
        flag_stack[-1] = new_flags
        return next_idx, "atom"
    flag_stack.append(flag_stack[-1])
    return idx + 1, "open"


def _step_regex_token(
    pattern: str,
    idx: int,
    flag_stack: list[int],
) -> tuple[int, str]:
    """Advance one regex token at idx, returning (next_idx, 'atom'|'open'|'close')."""
    ch = pattern[idx]
    if ch == "\\":
        return min(idx + 2, len(pattern)), "atom"
    if ch == "[":
        return _skip_char_class(pattern, idx), "atom"
    if (flag_stack[-1] & re.VERBOSE) and ch == "#":
        return _skip_verbose_comment(pattern, idx), "atom"
    if ch == ")":
        if len(flag_stack) > 1:
            flag_stack.pop()
        return idx + 1, "close"
    if ch == "(":
        return _step_paren_token(pattern, idx, flag_stack)
    return idx + 1, "atom"


def _find_matching_paren(pattern: str, open_paren: int, flags: int) -> int:
    """Return index of the closing ')' matching '(' at open_paren."""
    flag_stack = [flags]
    depth = 1
    idx = open_paren + 1
    length = len(pattern)
    while idx < length:
        idx, kind = _step_regex_token(pattern, idx, flag_stack)
        if kind == "open":
            depth += 1
        elif kind == "close":
            depth -= 1
            if depth == 0:
                return idx - 1
    raise re.error("missing ), unterminated subpattern", pattern, open_paren)


def _split_top_level_alternation(pattern: str, flags: int) -> tuple[list[str], int]:
    """Split pattern on top-level '|' and return (branches, depth0_flags)."""
    flag_stack = [flags]
    branches: list[str] = []
    depth = 0
    start = 0
    idx = 0
    length = len(pattern)
    while idx < length:
        if depth == 0 and pattern[idx] == "|":
            branches.append(pattern[start:idx])
            idx += 1
            start = idx
            continue
        idx, kind = _step_regex_token(pattern, idx, flag_stack)
        if kind == "open":
            depth += 1
        elif kind == "close" and depth > 0:
            depth -= 1
    branches.append(pattern[start:])
    return branches, flag_stack[0]


def _ends_with_match_any_tail(pattern: str, flags: int) -> bool:
    """Return True when pattern ends with a top-level unescaped [\\s\\S]*."""
    if not pattern.endswith("[\\s\\S]*"):
        return False
    target_bracket = len(pattern) - 7
    flag_stack = [flags]
    depth = 0
    idx = 0
    while idx < target_bracket:
        idx, kind = _step_regex_token(pattern, idx, flag_stack)
        if kind == "open":
            depth += 1
        elif kind == "close" and depth > 0:
            depth -= 1
    return idx == target_bracket and depth == 0


def _ends_with_verbose_flag(pattern: str, flags: int) -> bool:
    """Return True when re.VERBOSE is active at the end of pattern."""
    flag_stack = [flags]
    idx = 0
    length = len(pattern)
    while idx < length:
        idx, _ = _step_regex_token(pattern, idx, flag_stack)
    return bool(flag_stack[-1] & re.VERBOSE)


def _positions_to_intervals(positions: list[int]) -> list[tuple[int, int]]:
    """Collapse sorted unique positions into maximal contiguous [start, end] intervals."""
    if not positions:
        return []
    intervals: list[tuple[int, int]] = []
    start = positions[0]
    end = positions[0]
    for pos in positions[1:]:
        if pos == end + 1:
            end = pos
        else:
            intervals.append((start, end))
            start = pos
            end = pos
    intervals.append((start, end))
    return intervals


def _build_lookahead(
    positions: list[int],
    subject_len: int,
    is_positive: bool,
) -> str:
    """Build one zero-width native lookahead matching any end position in positions."""
    if not positions:
        return "(?!)" if is_positive else "(?:)"
    branches: list[str] = []
    for start, end in _positions_to_intervals(positions):
        lo = subject_len - end
        hi = subject_len - start
        if lo == hi:
            branches.append("" if lo == 0 else f"[\\s\\S]{{{lo}}}")
        else:
            branches.append(f"[\\s\\S]{{{lo},{hi}}}")
    body = branches[0] if len(branches) == 1 else f"(?:{'|'.join(branches)})"
    return f"(?={body}\\Z)" if is_positive else f"(?!{body}\\Z)"


def _collect_end_positions(
    compiled: re.Pattern[str],
    subject: str,
    matches_end: Callable[[int, int], bool],
) -> list[int]:
    """Collect sorted match end positions in subject using compiled and matches_end."""
    found: set[int] = set()
    cur = 0
    limit = len(subject)
    while cur <= limit:
        match = compiled.search(subject, cur)
        if match is None:
            break
        found.add(match.end())
        start = match.start()
        for pos in range(start, limit + 1):
            if pos not in found and matches_end(start, pos):
                found.add(pos)
        cur = start + 1
    return sorted(found)


class _BranchMatcher:
    """Computes match end positions for a single alternation-free lookbehind branch."""

    def __init__(
        self,
        *,
        prefix_compiled: _CompiledPattern | None = None,
        compiled: _CompiledPattern | None = None,
    ) -> None:
        self._prefix_compiled = prefix_compiled
        self._compiled = compiled

    def end_positions(self, subject: str) -> list[int]:
        """Return sorted unique end indices in subject where this branch matches."""
        if self._prefix_compiled is not None:
            return self._prefix_end_positions(self._prefix_compiled, subject)
        if isinstance(self._compiled, _VariableLookbehindPattern):
            return self._nested_end_positions(self._compiled, subject)
        if isinstance(self._compiled, re.Pattern):
            compiled = self._compiled
            return _collect_end_positions(
                compiled,
                subject,
                lambda start, pos: compiled.fullmatch(subject, start, pos) is not None,
            )
        raise TypeError("invalid branch matcher configuration")

    def _prefix_end_positions(
        self,
        prefix_compiled: _CompiledPattern,
        subject: str,
    ) -> list[int]:
        limit = len(subject)
        if isinstance(prefix_compiled, _VariableLookbehindPattern):
            ends = self._nested_end_positions(prefix_compiled, subject)
            return [] if not ends else list(range(ends[0], limit + 1))

        best_end: int | None = None
        cur = 0
        while cur <= limit:
            if best_end is not None and cur >= best_end:
                break
            match = prefix_compiled.search(subject, cur)
            if match is None:
                break
            start = match.start()
            if best_end is not None and start >= best_end:
                break
            match_end = match.end()
            upper = match_end if best_end is None else min(match_end, best_end)
            if best_end is None or match_end < best_end:
                best_end = match_end
            for pos in range(start, upper):
                if prefix_compiled.fullmatch(subject, start, pos) is not None:
                    best_end = pos
                    break
            cur = start + 1
        return [] if best_end is None else list(range(best_end, limit + 1))

    def _nested_end_positions(
        self,
        compiled: _VariableLookbehindPattern,
        subject: str,
    ) -> list[int]:
        concrete = compiled._build_concrete_pattern(subject)
        concrete_re = re.compile(concrete, compiled._flags)
        needs_newline = _ends_with_verbose_flag(concrete, compiled._flags)
        wrapped = f"(?:{concrete}\n)" if needs_newline else f"(?:{concrete})"
        limit = len(subject)
        end_re_cache: dict[int, re.Pattern[str]] = {}

        def _matches_nested(start: int, pos: int) -> bool:
            end_re = end_re_cache.get(pos)
            if end_re is None:
                rem = limit - pos
                tail = "\\Z" if rem == 0 else f"[\\s\\S]{{{rem}}}\\Z"
                end_re = re.compile(f"{wrapped}(?={tail})", compiled._flags)
                end_re_cache[pos] = end_re
            return end_re.match(subject, start) is not None

        return _collect_end_positions(concrete_re, subject, _matches_nested)


class _LookbehindMatcher:
    """Computes match end positions for an extracted lookbehind pattern."""

    def __init__(self, branches: tuple[_BranchMatcher, ...]) -> None:
        self._branches = branches

    def end_positions(self, subject: str) -> list[int]:
        """Return sorted unique end indices in subject across all branches."""
        if len(self._branches) == 1:
            return self._branches[0].end_positions(subject)
        merged: set[int] = set()
        for branch in self._branches:
            merged.update(branch.end_positions(subject))
        return sorted(merged)


def _compile_branch_matcher(branch: str, flags: int) -> _BranchMatcher:
    """Compile one lookbehind branch with fast-path detection for trailing [\\s\\S]*."""
    if _ends_with_match_any_tail(branch, flags):
        prefix_compiled = _compile_with_variable_lookbehinds(branch[:-7], flags)
        return _BranchMatcher(prefix_compiled=prefix_compiled)
    compiled = _compile_with_variable_lookbehinds(branch, flags)
    return _BranchMatcher(compiled=compiled)


def _compile_lookbehind_matcher(inner: str, flags: int) -> _LookbehindMatcher:
    """Compile inner lookbehind body, splitting top-level alternation when standalone-valid."""
    branches, depth0_flags = _split_top_level_alternation(inner, flags)
    if len(branches) > 1:
        try:
            compiled_branches = tuple(
                _compile_branch_matcher(branch, flags if idx == 0 else depth0_flags)
                for idx, branch in enumerate(branches)
            )
            return _LookbehindMatcher(compiled_branches)
        except re.error:
            pass
    return _LookbehindMatcher((_compile_branch_matcher(inner, flags),))


class _VariableLookbehindPattern:
    """Compiled regex wrapper rewriting variable-width lookbehinds into native lookaheads."""

    def __init__(
        self,
        literal_chunks: tuple[str, ...],
        checks: tuple[tuple[bool, _LookbehindMatcher], ...],
        flags: int,
    ) -> None:
        self._literal_chunks = literal_chunks
        self._checks = checks
        self._flags = flags

    def _build_concrete_pattern(self, subject: str) -> str:
        subject_len = len(subject)
        parts: list[str] = [self._literal_chunks[0]]
        for (is_positive, matcher), chunk in zip(self._checks, self._literal_chunks[1:]):
            positions = matcher.end_positions(subject)
            parts.append(_build_lookahead(positions, subject_len, is_positive))
            parts.append(chunk)
        return "".join(parts)

    def search(self, subject: str) -> re.Match[str] | None:
        """Search subject using native Python backtracking over lookahead intervals."""
        concrete_pattern = self._build_concrete_pattern(subject)
        return re.search(concrete_pattern, subject, self._flags)


def _extract_variable_lookbehinds(
    pattern: str,
    flags: int,
) -> tuple[list[str], list[tuple[bool, str, int]]]:
    """Split pattern into literal chunks and variable-width lookbehind placeholders."""
    flag_stack = [flags]
    literal_chunks: list[str] = []
    placeholders: list[tuple[bool, str, int]] = []
    chunk_start = 0
    idx = 0
    length = len(pattern)
    while idx < length:
        if pattern.startswith(_LOOKBEHIND_PREFIXES, idx):
            effective_flags = flag_stack[-1]
            close_idx = _find_matching_paren(pattern, idx, effective_flags)
            lb_full = pattern[idx : close_idx + 1]
            try:
                re.compile(lb_full, effective_flags)
            except re.error as lb_exc:
                if "look-behind requires fixed-width pattern" not in str(lb_exc):
                    raise
                literal_chunks.append(pattern[chunk_start:idx])
                is_positive = pattern.startswith("(?<=", idx)
                placeholders.append((is_positive, pattern[idx + 4 : close_idx], effective_flags))
                idx = close_idx + 1
                chunk_start = idx
                continue
            idx = close_idx + 1
            continue
        idx, _ = _step_regex_token(pattern, idx, flag_stack)
    literal_chunks.append(pattern[chunk_start:])
    return literal_chunks, placeholders


def _compile_with_variable_lookbehinds(
    pattern: str,
    flags: int,
) -> _CompiledPattern:
    """Compile pattern, rewriting variable-width lookbehinds into native lookaheads."""
    try:
        return re.compile(pattern, flags)
    except re.error as exc:
        if "look-behind requires fixed-width pattern" not in str(exc):
            raise

    literal_chunks, placeholders = _extract_variable_lookbehinds(pattern, flags)
    if not placeholders:
        return re.compile(pattern, flags)

    re.compile("(?:)".join(literal_chunks), flags)
    checks = tuple(
        (is_positive, _compile_lookbehind_matcher(inner, effective_flags))
        for is_positive, inner, effective_flags in placeholders
    )
    return _VariableLookbehindPattern(tuple(literal_chunks), checks, flags)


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


def _extract_subject(target: Any, trace: CanonicalTrace) -> tuple[str | None, str | None]:
    """Extract the subject text for a regex or llm grader, returning (subject, error_details)."""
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
    return None, f"unsupported subject target: {target!r}"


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
    subject, subject_error = _extract_subject(grader.config.get("target"), trace)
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
    elif isinstance(focus, dict):
        subject, subject_error = _extract_subject(focus, trace)
        if subject_error is not None or subject is None:
            return _build_result(
                grader,
                passed=False,
                details=subject_error or "missing llm subject",
            )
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


def _evaluate_bash_command(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None,
) -> GraderResult:
    """Evaluate a bash_command grader over the trace tool calls."""
    del judge
    passed, details = evaluate_bash_command(grader.config, trace.tool_invocations)
    return _build_result(grader, passed=passed, details=details)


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
register_grader("bash_command", _evaluate_bash_command)
