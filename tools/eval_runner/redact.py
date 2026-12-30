"""Redaction of secrets from eval-runner text and data before they are written out.

Text is scanned for the spellings of secret environment values and for a fixed
set of API key formats. Structures are rebuilt so that only values under
allowlisted field names survive. Python standard library only; this module
imports no other eval_runner module.
"""

from __future__ import annotations

import json
import os
import re
import sys
import traceback
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"

_SECRET_SUFFIXES = ("KEY", "TOKEN", "SECRET", "PASSWORD")
_MIN_SECRET_LENGTH = 8

# Not glued to a preceding word, but allowed right after a written-out \n, \r or \t.
_KEY_LEFT_BOUNDARY = r"(?:(?<![A-Za-z0-9_])|(?<=\\[nrt]))"
_KEY_BODIES = (
    r"sk-[A-Za-z0-9_-]{20,}",
    r"AIza[A-Za-z0-9_-]{35}",
    r"gh[pousr]_[A-Za-z0-9]{36,}",
    r"github_pat_[A-Za-z0-9_]{22,}",
    r"AKIA[0-9A-Z]{16}(?![0-9A-Z])",
)
_KEY_PATTERNS = tuple(re.compile(_KEY_LEFT_BOUNDARY + body) for body in _KEY_BODIES)

_ID_LEVELS_BY_NAME = {
    "by_harness": 1,
    "harnesses": 1,
    "arms": 1,
    "cases": 2,
}
_COUNT_MAP_NAME = "skipped_grader_counts"
_FILES_MAP_NAME = "files"
_HOOK_FAILURE_LINE = "eval runner failed; the traceback could not be redacted and is withheld."

_ALLOWED_NAME_LIST = (
    # Saved run
    "run_key trace grader_results score passed unscored timestamp schema_version case_id "
    "harness arm run_index judge status exit_status tool_invocations tool input "
    "assistant_final_message full_trace_text rate_limited timed_out workspace_snapshot "
    "duration_seconds name grader_type skipped details votes http_error status_code "
    "error_type message",
    # Tool inputs the adapters write
    "command file_path old_string new_string content description prompt subagent_type "
    "model skill args",
    # Run settings file
    "fingerprint max_runs global harnesses cases timeout judge_model judge_url env_model "
    "reasoning_effort max_thinking_tokens max_output_tokens subagent_model opus_alias "
    "sonnet_alias haiku_alias settings_model settings_effort settings_thinking settings_env "
    "opencode_config case grader",
    # Run settings names again with the judge_ prefix
    "judge_env_model judge_reasoning_effort judge_max_thinking_tokens judge_max_output_tokens "
    "judge_subagent_model judge_opus_alias judge_sonnet_alias judge_haiku_alias "
    "judge_settings_model judge_settings_effort judge_settings_thinking judge_settings_env",
    # Keys of settings_env (fingerprint._CLAUDE_ENV_FIELDS)
    "ANTHROPIC_MODEL CLAUDE_CODE_EFFORT_LEVEL MAX_THINKING_TOKENS "
    "CLAUDE_CODE_MAX_OUTPUT_TOKENS CLAUDE_CODE_SUBAGENT_MODEL "
    "ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL "
    "ANTHROPIC_DEFAULT_HAIKU_MODEL",
    # Report
    "summary threshold meets_threshold total_runs scored_runs unscored_runs errored_runs "
    "timed_out_runs passed_runs pass_rate mean_score skipped_graders skipped_grader_count "
    "skipped_grader_counts skipped_cases outcomes by_harness arms ablation_delta runs "
    "runs_not_executed run reason agent_failures infrastructure_blocks "
    "harness_format_mismatches passes full partial with without claude agy opencode",
    # Grader type names (cases.py and graders.py) and the bash tool-call name
    "regex tool_used tool_order llm bash_command",
    # Example id
    "eval-id",
    # Name the scaffold snapshot writer uses for its file map (scaffold.py workspace_snapshot)
    "files",
    # Exported run field (export.py unscored run flag)
    "scored",
    # Manifest fields (manifest.py)
    "algorithm entries file sha256 manifest_sha256",
)

ALLOWED_NAMES = frozenset(
    name.casefold() for group in _ALLOWED_NAME_LIST for name in group.split()
)


def _env_mapping(env: Mapping[str, str] | None) -> Mapping[str, str]:
    """Return env, or the process environment read now when env is None."""
    return os.environ if env is None else env


def secret_values(env: Mapping[str, str]) -> list[str]:
    """Return the secret values found in an environment mapping, longest first.

    A secret is the value of a variable whose upper-cased name ends with KEY,
    TOKEN, SECRET or PASSWORD and whose value has 8 characters or more.
    When such a value begins or ends with white space, the value with both ends
    trimmed is a secret too, if it still has 8 characters or more. The value as
    it stands is kept as well. A value with no white space at its ends gives
    only itself.
    """
    found = set()
    for name, value in env.items():
        if not isinstance(value, str) or len(value) < _MIN_SECRET_LENGTH:
            continue
        if name.upper().endswith(_SECRET_SUFFIXES):
            found.add(value)
            trimmed = value.strip()
            if len(trimmed) >= _MIN_SECRET_LENGTH:
                found.add(trimmed)
    return sorted(found, key=len, reverse=True)


def _upper_hex(text: str) -> str:
    """Return text with the hex digits of every backslash-u escape upper-cased."""
    return re.sub(
        r"\\u([0-9a-f]{4})",
        lambda match: "\\u" + match.group(1).upper(),
        text,
    )


def _json_forms(text: str) -> set[str]:
    """Return the JSON-escaped forms of text, ASCII and non-ASCII, with upper-cased hex variants."""
    forms = set()
    for encoded in (
        json.dumps(text)[1:-1],
        json.dumps(text, ensure_ascii=False)[1:-1],
    ):
        forms.add(encoded)
        forms.add(_upper_hex(encoded))
    return forms


def _python_forms(text: str) -> set[str]:
    """Return the repr() and ascii() forms of text, each with and without an escaped single quote.

    The escaped single quote appears when Python quotes the text with single quotes.
    Appending a double quote before the call forces that quoting.
    """
    forms = set()
    for writer in (repr, ascii):
        forms.add(writer(text)[1:-1])
        forms.add(writer(text + '"')[1:-2])
    return forms


def _escaped_forms(text: str) -> set[str]:
    """Return one round of escaped spellings: JSON, repr and ascii forms, each with a slash variant."""
    forms = _json_forms(text) | _python_forms(text)
    forms |= {form.replace("/", "\\/") for form in forms}
    return forms


def _spellings(secret: str) -> set[str]:
    """Return every spelling of one secret: the raw value, then two escape rounds.

    The first round applies _escaped_forms, slash-escaped variant included. Every
    spelling of the first round gets a second round of JSON, repr and ascii forms only,
    without the slash variant, so a secret nested inside a JSON or Python string is also found.
    """
    first_round = {secret} | _escaped_forms(secret)
    second_round = set()
    for spelling in first_round:
        second_round |= _json_forms(spelling) | _python_forms(spelling)
    return first_round | second_round


def _occurrences(text: str, needle: str):
    """Yield the (start, end) span of every occurrence of needle, overlapping ones included."""
    start = 0
    while True:
        index = text.find(needle, start)
        if index < 0:
            return
        yield index, index + len(needle)
        start = index + 1


def _merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Return the spans with overlapping ones merged, in order of start."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


class _Redactor:
    """Redacts text and structures for one fixed set of secret values."""

    def __init__(self, secrets: list[str]) -> None:
        """Collect the spellings of every secret once, for reuse across calls."""
        spellings: set[str] = set()
        for secret in secrets:
            spellings |= _spellings(secret)
        self._spellings = sorted(spellings, key=len, reverse=True)

    def text(self, text: str) -> str:
        """Return text with every secret spelling and key-format match replaced by REDACTED."""
        if not text:
            return text
        spans: list[tuple[int, int]] = []
        for spelling in self._spellings:
            spans.extend(_occurrences(text, spelling))
        for pattern in _KEY_PATTERNS:
            spans.extend(match.span() for match in pattern.finditer(text))
        if not spans:
            return text
        pieces: list[str] = []
        position = 0
        for start, end in _merge(spans):
            pieces.append(text[position:start])
            pieces.append(REDACTED)
            position = end
        pieces.append(text[position:])
        return "".join(pieces)

    def data(self, value: Any) -> Any:
        """Return a redacted copy of value; the input is never changed."""
        return self._walk(value, name=None, off=False, id_levels=0, path=set(), at_id=False)

    def strings(self, value: Any) -> Any:
        """Return a copy with every string and dict key redacted; other scalars are kept."""
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, Mapping):
            return {
                (self.text(key) if isinstance(key, str) else key): self.strings(item)
                for key, item in value.items()
            }
        if isinstance(value, (list, tuple)):
            return [self.strings(item) for item in value]
        return value

    def _walk(self, node, name, off, id_levels, path, at_id):
        """Return the redacted copy of one node that stands under name.

        at_id is True when name is an ID key (a case, harness or arm id), not a field name.
        """
        if not _is_container(node):
            return self._scalar(node, name, off)
        node_id = id(node)
        if node_id in path:
            return REDACTED
        path.add(node_id)
        try:
            if isinstance(node, Mapping):
                return self._walk_dict(node, name, off, id_levels, path, at_id)
            return [self._walk(item, name, off, id_levels, path, at_id) for item in node]
        finally:
            path.discard(node_id)

    def _walk_dict(self, node, name, off, id_levels, path, at_id):
        """Return the redacted copy of a dict; keys are ID positions while id_levels is above 0."""
        keeps_counts = name is not None and name.casefold() == _COUNT_MAP_NAME and not off
        if not at_id and name is not None and name.casefold() == _FILES_MAP_NAME:
            # Every value under a key of a files map is file text, whatever the key is.
            # A case or harness id spelled files is an ID, not a files map.
            off = True
        result = {}
        for key, value in node.items():
            out_key = self.text(key) if isinstance(key, str) else key
            child_name = key if isinstance(key, str) else None
            is_count = isinstance(value, int) and not isinstance(value, bool)
            if id_levels == 0 and keeps_counts and is_count:
                result[out_key] = value
                continue
            child_off, child_levels = _child_context(child_name, off, id_levels)
            result[out_key] = self._walk(
                value, child_name, child_off, child_levels, path, id_levels > 0
            )
        return result

    def _scalar(self, value, name, off):
        """Keep a scalar only under an allowlisted name with no off-list ancestor.

        Only str, int, float, bool and None are kept; every other type becomes REDACTED.
        """
        if off or not _is_allowed(name):
            return REDACTED
        if isinstance(value, str):
            return self.text(value)
        if value is None or isinstance(value, (bool, int, float)):
            return value
        return REDACTED


def _is_container(value: Any) -> bool:
    """Return True for the node kinds that are walked (mappings, sequences and sets)."""
    return isinstance(value, (Mapping, list, tuple, set, frozenset))


def _child_context(child_name: str | None, off: bool, id_levels: int) -> tuple[bool, int]:
    """Return the (off, id_levels) pair for a dict value stored under child_name."""
    if id_levels > 0:
        return off, id_levels - 1
    child_off = off or not _is_allowed(child_name)
    child_levels = _ID_LEVELS_BY_NAME.get(child_name.casefold(), 0) if child_name else 0
    return child_off, child_levels


def _is_allowed(name: str | None) -> bool:
    """Return True when name, compared case-folded, is on the allowlist."""
    return name is not None and name.casefold() in ALLOWED_NAMES


def redact_text(text: str, env: Mapping[str, str] | None = None) -> str:
    """Return text with every secret spelling and key-format match replaced by REDACTED.

    When env is None, the process environment is read at call time.
    Text with no match is returned unchanged.
    """
    return _Redactor(secret_values(_env_mapping(env))).text(text)


def sanitize_ascii(text: str, env: Mapping[str, str] | None = None) -> str:
    """Redact secrets and replace non-ASCII characters for safe output."""
    return redact_text(text, env).encode("ascii", errors="replace").decode("ascii")


def redact_strings(value: Any, env: Mapping[str, str] | None = None) -> Any:
    """Return a copy of a structure with every string and dict key passed through redact_text.

    Unlike redact_data, no allowlist applies: names and non-string scalars are kept.
    Strings, mappings of any kind (collections.abc.Mapping), lists and tuples are walked;
    a set, bytes or other container passes through unchanged.
    When env is None, the process environment is read at call time.
    """
    return _Redactor(secret_values(_env_mapping(env))).strings(value)


def redact_data(value: Any, env: Mapping[str, str] | None = None) -> Any:
    """Return a redacted copy of a structure; the input is never changed.

    Scalars are kept only under allowlisted names; every other scalar becomes
    REDACTED. Dict keys and string values are passed through redact_text.
    """
    return _Redactor(secret_values(_env_mapping(env))).data(value)


class RedactingStream:
    """Write-side wrapper that redacts text before it reaches the wrapped stream.

    Attributes other than write are delegated to the wrapped stream.
    """

    def __init__(self, stream, env: Mapping[str, str] | None = None) -> None:
        """Store the wrapped stream and the environment used for redaction."""
        self._stream = stream
        self._env = env

    def write(self, text: str) -> int:
        """Write the redacted text to the wrapped stream and return the length of the input."""
        self._stream.write(redact_text(text, self._env))
        return len(text)

    def writelines(self, lines) -> None:
        """Write each redacted line to the wrapped stream, in order."""
        for line in lines:
            self.write(line)

    def __getattr__(self, name: str) -> Any:
        """Delegate every other attribute to the wrapped stream."""
        stream = self.__dict__.get("_stream")
        if stream is None:
            raise AttributeError(name)
        return getattr(stream, name)


def _print_redacted_traceback(exc_type, exc, tb) -> None:
    """Write the redacted traceback, chained exceptions included, to stderr.

    When redaction or formatting fails, write only the fixed failure line.
    """
    try:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        sys.stderr.write(redact_text(text))
    except BaseException:  # The hook must never leak the raw traceback, even on Ctrl-C.
        sys.stderr.write(_HOOK_FAILURE_LINE + "\n")


def install_excepthook() -> None:
    """Install an excepthook that prints the redacted traceback instead of the raw one."""
    sys.excepthook = _print_redacted_traceback
