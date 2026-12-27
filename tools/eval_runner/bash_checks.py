"""Config validation and evaluation for the bash_command grader type.

A bash_command check counts the shell commands (and file edits) of a trace that match a
matcher, optionally only those in front of a gate event. Commands come from shell_reader; each
Bash call is read once per evaluation.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from typing import Any

from .shell_reader import UnreadableCommand, read_commands

_MATCHER_KEYS = frozenset(("command", "flags", "without_flags", "args", "without_args", "writes"))
_TOP_KEYS = _MATCHER_KEYS | frozenset(("min", "max", "before_first"))
_NEEDS_COMMAND = ("flags", "without_flags", "args", "without_args")
_FILE_TOOLS = {"Edit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}
_PYTHONS = frozenset(("python", "python3"))
_PY_STOP = frozenset(("-m", "-c"))
_PY_VALUE_OPTIONS = frozenset(("-W", "-X"))
_GIT_VALUE_OPTIONS = frozenset(
    ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source")
)
_GLOBAL_VALUES = {
    "git": _GIT_VALUE_OPTIONS,
    "gh": frozenset(("-R", "--repo", "--hostname")),
    "python": _PY_VALUE_OPTIONS,
    "python3": _PY_VALUE_OPTIONS,
}
_ARRAY_OPTION_PROGRAMS = frozenset(("git", "gh"))
_GH_REPO_OPTIONS = frozenset(("-R", "--repo"))
_ARRAY_WORD = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\[[@*]\]\}")
_DETAIL_CHARS = 80


@dataclass(frozen=True)
class _Matcher:
    """A compiled matcher; commands is None when the matcher has no command key."""

    commands: tuple[tuple[str, tuple[str, ...]], ...] | None
    flags: tuple[tuple[str, ...], ...]
    without_flags: tuple[tuple[str, ...], ...]
    args: tuple[tuple[str, ...], ...]
    without_args: tuple[tuple[str, ...], ...]
    writes: tuple[str, ...] | None


@dataclass(frozen=True)
class _Event:
    """One counted event: a shell command, a file edit, or an unreadable Bash call."""

    argv: tuple[str, ...] | None
    writes: tuple[str, ...]
    unreadable: str | None = None
    text: str = ""


def _command_words(text: Any) -> tuple[str, ...]:
    """Split one command string into words and refuse option-like command words."""
    if not isinstance(text, str):
        raise ValueError("command must be a string or a non-empty list of strings")
    words = tuple(text.split())
    if not words:
        raise ValueError("command must not be empty")
    program = words[0]
    if program.startswith("-"):
        raise ValueError(f"command word {program!r} must not start with '-'")
    if "/" in program:
        raise ValueError(f"command program {program!r} holds '/' and could never match")
    for word in words:
        if word.startswith("#"):
            raise ValueError(f"command word {word!r} starts a comment and could never match")
    for word in words[1:]:
        if word.startswith("-") and not (program in _PYTHONS and word in _PY_STOP):
            raise ValueError(f"command word {word!r} must not start with '-'")
    return words


def _command_spec(value: Any) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Return (program, further words) for each alternative of a command key."""
    if isinstance(value, str):
        texts = [value]
    elif isinstance(value, list) and value:
        texts = value
    else:
        raise ValueError("command must be a string or a non-empty list of strings")
    specs = []
    for text in texts:
        words = _command_words(text)
        specs.append((words[0], words[1:]))
    return tuple(specs)


def _writes_spec(value: Any) -> tuple[str, ...]:
    """Return the glob alternatives of a writes key."""
    items = [value] if isinstance(value, str) else value
    if not isinstance(items, list) or not items:
        raise ValueError("writes must be a non-empty glob string or list of glob strings")
    for item in items:
        if not isinstance(item, str) or not item:
            raise ValueError("writes must be a non-empty glob string or list of glob strings")
    return tuple(items)


def _alternatives_spec(value: Any, key: str, is_flag: bool) -> tuple[tuple[str, ...], ...]:
    """Return one tuple of alternatives per item; is_flag says whether items are flags or args."""
    if not isinstance(value, list) or not value:
        raise ValueError(f"{key} must be a non-empty list")
    items = []
    for item in value:
        if not isinstance(item, str) or not item:
            raise ValueError(f"{key} items must be non-empty strings")
        alternatives = tuple(item.split("|"))
        for alt in alternatives:
            if not alt:
                raise ValueError(f"{key} item {item!r} has an empty alternative")
            if alt.startswith("-") != is_flag:
                kind = "flag" if is_flag else "argument"
                raise ValueError(f"{key} {kind} {alt!r} has the wrong leading '-'")
            if is_flag and alt == "--":
                raise ValueError(f"{key} item {item!r} holds '--', which could never match")
        items.append(alternatives)
    return tuple(items)


def _int_bound(value: Any, key: str) -> int:
    """Return value when it is an integer >= 0 (booleans are refused)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{key} must be an integer >= 0")
    return value


def _compile_matcher(config: dict[str, Any], where: str) -> _Matcher:
    """Validate and compile a matcher (the check itself or a before_first mapping)."""
    unknown = [key for key in config if key not in _MATCHER_KEYS]
    if unknown:
        raise ValueError(f"{where}: unknown key {unknown[0]!r}")
    commands = _command_spec(config["command"]) if "command" in config else None
    writes = _writes_spec(config["writes"]) if "writes" in config else None
    if commands is None and writes is None:
        raise ValueError(f"{where}: needs command or writes")
    for key in _NEEDS_COMMAND:
        if key in config and commands is None:
            raise ValueError(f"{where}: {key} needs command")
    return _Matcher(
        commands=commands,
        flags=_alternatives_spec(config["flags"], "flags", True) if "flags" in config else (),
        without_flags=(
            _alternatives_spec(config["without_flags"], "without_flags", True)
            if "without_flags" in config
            else ()
        ),
        args=_alternatives_spec(config["args"], "args", False) if "args" in config else (),
        without_args=(
            _alternatives_spec(config["without_args"], "without_args", False)
            if "without_args" in config
            else ()
        ),
        writes=writes,
    )


def _compile_gate(value: Any) -> _Matcher:
    """Compile a before_first value: the word "write" or a matcher mapping."""
    if value == "write":
        return _Matcher(None, (), (), (), (), ("*",))
    if isinstance(value, dict) and value:
        return _compile_matcher(value, "before_first")
    raise ValueError("before_first must be 'write' or a non-empty mapping of matcher keys")


def _compile(config: Any) -> tuple[_Matcher, int, int | None, _Matcher | None]:
    """Validate a bash_command config; return (check, min, max, gate) with defaults applied."""
    if not isinstance(config, dict):
        raise ValueError("bash_command config must be a mapping")
    unknown = [key for key in config if key not in _TOP_KEYS]
    if unknown:
        raise ValueError(f"unknown key {unknown[0]!r} in bash_command config")
    check = _compile_matcher({k: v for k, v in config.items() if k in _MATCHER_KEYS}, "check")
    max_value = _int_bound(config["max"], "max") if "max" in config else None
    if "min" in config:
        min_value = _int_bound(config["min"], "min")
    else:
        min_value = 0 if max_value is not None else 1
    if max_value is not None and min_value > max_value:
        raise ValueError("min must be <= max")
    if "min" in config and min_value == 0 and max_value is None:
        raise ValueError("min 0 needs max; without max the check always passes")
    gate = _compile_gate(config["before_first"]) if "before_first" in config else None
    return check, min_value, max_value, gate


def validate_bash_command_config(config: dict) -> None:
    """Raise ValueError with the reason when a bash_command front matter config is not valid."""
    _compile(config)


def _strip_dot(path: str) -> str:
    """Drop one leading './' from a path or pattern."""
    return path[2:] if path.startswith("./") else path


def _path_matches(word: str, pattern: str) -> bool:
    """Match a path word against a glob; patterns without '/' also match the base name."""
    word = _strip_dot(word)
    pattern = _strip_dot(pattern)
    if "/" not in pattern:
        return fnmatchcase(word, pattern) or fnmatchcase(word.rpartition("/")[2], pattern)
    return fnmatchcase(word, pattern) or fnmatchcase(word, "*/" + pattern)


def _flag_matches(word: str, item: str) -> bool:
    """Match one command word against one flag alternative."""
    if item.startswith("--"):
        return word == item or word.startswith(item + "=")
    if len(item) == 2:
        if len(word) < 2 or not word.startswith("-") or word.startswith("--"):
            return False
        letter = item[1]
        return word[1] == letter or (word[1:].isalpha() and letter in word[1:])
    return word == item or word.startswith(item + "=")


def _whole_word_matches(word: str, item: str) -> bool:
    """Match a cluster as written against a flag item of more than one letter."""
    return len(item) > 2 and _flag_matches(word, item)


def _python_words(rest: tuple[str, ...]) -> tuple[tuple[str, str | None], ...]:
    """Split python's leading option clusters (-Im, -mpip, -Bc) into separate option words.

    Each letter is one flag. -m or -c ends the cluster and its attached rest is the next word.
    -W and -X take the rest of their word as a value, so they end the cluster too; when nothing
    is attached, the next word is their value and is kept as is.
    Return (split word, word as written or None) pairs. The written word sits on the first split
    word of its cluster, so it is searched once and not when that word is a skipped option.
    """
    pairs: list[tuple[str, str | None]] = []
    index = 0
    while index < len(rest):
        word = rest[index]
        if len(word) < 2 or not word.startswith("-") or word.startswith("--"):
            pairs.extend((item, None) for item in rest[index:])
            break
        ends_at_switch = False
        skips_value = False
        first = len(pairs)
        for pos in range(1, len(word)):
            letter = word[pos]
            if letter in ("W", "X"):
                if pos + 1 < len(word):
                    pairs.append(("-" + letter + word[pos + 1 :], None))
                else:
                    pairs.append(("-" + letter, None))
                    if index + 1 < len(rest):
                        pairs.append((rest[index + 1], None))
                        skips_value = True
                break
            pairs.append(("-" + letter, None))
            if letter in ("m", "c"):
                if pos + 1 < len(word):
                    pairs.append((word[pos + 1 :], None))
                ends_at_switch = True
                break
        if len(word) > 2:
            pairs[first] = (pairs[first][0], word)
        if ends_at_switch:
            pairs.extend((item, None) for item in rest[index + 1 :])
            break
        index += 2 if skips_value else 1
    return tuple(pairs)


def _globals_end(program: str, rest: tuple[str, ...]) -> int:
    """Return how many leading words of rest are global options of program.

    For git and gh, a word that is exactly an array expansion (${name[@]} or ${name[*]}) is also
    skipped like an option without a value, since it stands for an options array in front of the
    subcommand. Python does not skip it, and a plain variable such as "$cmd" is never skipped.
    """
    value_options = _GLOBAL_VALUES.get(program)
    if value_options is None:
        return 0
    skips_arrays = program in _ARRAY_OPTION_PROGRAMS
    index = 0
    while index < len(rest) and (
        rest[index].startswith("-") or (skips_arrays and _ARRAY_WORD.fullmatch(rest[index]))
    ):
        if program in _PYTHONS and rest[index] in _PY_STOP:
            break
        index += 2 if rest[index] in value_options else 1
    return min(index, len(rest))


def _item_hit(item: tuple[str, ...], words: list[str], hit: Callable[[str, str], bool]) -> bool:
    """Return True when any word matches any alternative of one item."""
    return any(hit(word, alt) for word in words for alt in item)


def _rest_matches(
    matcher: _Matcher,
    body: tuple[str, ...],
    written: tuple[str | None, ...],
    further_len: int,
) -> bool:
    """Check flags and args of a matcher against the words after the global options.

    Flags match the split words, and the words as written (written runs parallel to body).
    """
    flag_words = []
    whole_words = []
    for word, raw in zip(body, written):
        if word == "--":
            break
        flag_words.append(word)
        if raw is not None:
            whole_words.append(raw)

    def present(item: tuple[str, ...]) -> bool:
        return _item_hit(item, flag_words, _flag_matches) or _item_hit(
            item, whole_words, _whole_word_matches
        )

    args = []
    after_double_dash = False
    for word in body[further_len:]:
        if after_double_dash:
            args.append(word)
        elif word == "--":
            after_double_dash = True
        elif not word.startswith("-"):
            args.append(word)
    return (
        all(present(item) for item in matcher.flags)
        and not any(present(item) for item in matcher.without_flags)
        and all(_item_hit(item, args, _path_matches) for item in matcher.args)
        and not any(_item_hit(item, args, _path_matches) for item in matcher.without_args)
    )


def _gh_repo_hoist(
    body: tuple[str, ...], written: tuple[str | None, ...], count: int
) -> tuple[tuple[str, ...], tuple[str | None, ...]]:
    """Move gh's repo options that stand between the first count command words to after them.

    A repo option is -R VALUE, --repo VALUE, --repo=VALUE or -RVALUE. The moved words keep their
    order and their written forms, so flags still see them and args see the same words as before.
    """
    command_at: list[int] = []
    moved_at: list[int] = []
    index = 0
    while len(command_at) < count and index < len(body):
        word = body[index]
        if word in _GH_REPO_OPTIONS and index + 1 < len(body):
            moved_at.extend((index, index + 1))
            index += 2
        elif word.startswith("--repo=") or (word.startswith("-R") and len(word) > 2):
            moved_at.append(index)
            index += 1
        else:
            command_at.append(index)
            index += 1
    if len(command_at) < count or not moved_at:
        return body, written
    order = command_at + moved_at + list(range(index, len(body)))
    return tuple(body[i] for i in order), tuple(written[i] for i in order)


def _command_matches(matcher: _Matcher, argv: tuple[str, ...]) -> bool:
    """Match a command's argv against the command alternatives and the other command keys."""
    if not argv:
        return False
    program = argv[0].rpartition("/")[2]
    rest = argv[1:]
    written: tuple[str | None, ...] = (None,) * len(rest)
    if program in _PYTHONS:
        pairs = _python_words(rest)
        rest = tuple(split for split, _ in pairs)
        written = tuple(raw for _, raw in pairs)
    for name, further in matcher.commands or ():
        if name != program:
            continue
        # Global options are skipped only for an entry with a further word; a bare entry sees them.
        start = _globals_end(program, rest) if further else 0
        body, body_written = rest[start:], written[start:]
        if program == "gh" and further:
            body, body_written = _gh_repo_hoist(body, body_written, len(further))
        if body[: len(further)] != further:
            continue
        if _rest_matches(matcher, body, body_written, len(further)):
            return True
    return False


def _event_matches(matcher: _Matcher, event: _Event) -> bool:
    """Return True when a counted event satisfies a matcher."""
    if event.unreadable is not None:
        return False
    if matcher.commands is not None:
        if event.argv is None or not _command_matches(matcher, event.argv):
            return False
    if matcher.writes is not None:
        paths = [_strip_dot(path) for path in event.writes]
        if not any(_path_matches(path, pattern) for path in paths for pattern in matcher.writes):
            return False
    return True


def _events(invocations: Any) -> list[_Event]:
    """Turn recorded tool calls into events, in recorded order; each Bash call is read once."""
    events: list[_Event] = []
    for call in invocations:
        tool = getattr(call, "tool", "")
        tool_input = getattr(call, "input", None)
        if not isinstance(tool_input, dict):
            tool_input = {}
        if tool == "Bash":
            text = tool_input.get("command", "")
            if not isinstance(text, str):
                text = ""
            try:
                commands = read_commands(text)
            except UnreadableCommand as exc:
                events.append(_Event(None, (), unreadable=str(exc), text=text))
                continue
            events.extend(_Event(command.argv, command.writes) for command in commands)
        elif tool in _FILE_TOOLS:
            path = tool_input.get(_FILE_TOOLS[tool])
            events.append(_Event(None, (path,) if isinstance(path, str) and path else ()))
    return events


@dataclass
class _Tally:
    """Counts and positions gathered by one pass over the events."""

    count: int = 0
    gate_index: int | None = None
    first_unreadable: int | None = None
    first_unreadable_before_gate: int | None = None


def _tally(events: list[_Event], check: _Matcher, gate: _Matcher | None) -> _Tally:
    """Count matching events up to the first gate event; record where unreadable calls fall."""
    tally = _Tally()
    for index, event in enumerate(events):
        if event.unreadable is not None:
            if tally.first_unreadable is None:
                tally.first_unreadable = index
            if tally.gate_index is None and tally.first_unreadable_before_gate is None:
                tally.first_unreadable_before_gate = index
            continue
        if tally.gate_index is not None:
            continue
        hit = _event_matches(check, event)
        if gate is not None and not hit and _event_matches(gate, event):
            tally.gate_index = index
            continue
        if hit:
            tally.count += 1
    return tally


def evaluate_bash_command(config: dict, invocations: Any) -> tuple[bool, str]:
    """Evaluate a bash_command config against recorded tool calls; return (passed, details)."""
    check, min_value, max_value, gate_matcher = _compile(config)
    events = _events(invocations)
    tally = _tally(events, check, gate_matcher)

    max_text = "none" if max_value is None else max_value
    bounds = f"count {tally.count}, min {min_value}, max {max_text}"
    if gate_matcher is not None:
        bounds += ", gate " + ("found" if tally.gate_index is not None else "none")
    failing: int | None = None
    if max_value is not None:
        failing = tally.first_unreadable
    elif gate_matcher is not None:
        failing = tally.first_unreadable_before_gate
    named = failing if failing is not None else tally.first_unreadable
    if named is not None:
        bad = events[named]
        bounds = f"unreadable command ({bad.unreadable}): {bad.text[:_DETAIL_CHARS]}; {bounds}"
    if failing is not None:
        return False, bounds
    gate_ok = gate_matcher is None or min_value < 1 or tally.gate_index is not None
    within_max = max_value is None or tally.count <= max_value
    passed = gate_ok and tally.count >= min_value and within_max
    return passed, bounds
