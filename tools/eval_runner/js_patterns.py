"""Check grader regular expressions for JavaScript compatibility."""

from __future__ import annotations

import re

from .contracts import GraderSpec

# One token of a Python pattern. Escapes, classes and comments are consumed
# whole so that their contents are never read as constructs.
_TOKEN_RE = re.compile(
    r"\(\?\#(?:\\.|[^\\)])*\)?"
    r"|(?P<anchor>\\[AZz])"
    r"|\\."
    r"|\[\^?\]?(?:\\.|[^\\\]])*\]?"
    r"|(?P<group>\(\?>|\(\?P<)"
    r"|\(\?(?P<flags>[aiLmsux]*(?:-[imsx]+)?)(?P<end>[:)])"
    r"|\(\?"
    r"|(?P<repeat>(?:[*+?]|\{(?:\d+(?:,\d*)?|,\d*)\})[+?]?)"
    r"|.",
    re.DOTALL,
)


def find_unportable(pattern: str) -> list[str]:
    """Return the constructs that JavaScript cannot run or reads differently."""
    found: list[str] = []
    for token in _TOKEN_RE.finditer(pattern):
        flags = token["flags"]
        repeat = token["repeat"]
        if (
            token["anchor"]
            or token["group"]
            or (flags is not None and (token["end"] == ")" or set(flags) - set("ims-")))
            or (repeat and len(repeat) > 1 and repeat.endswith("+"))
        ):
            found.append(token[0])
    return found


def grader_findings(grader: GraderSpec) -> list[str]:
    """Return the pattern findings for one grader."""
    fields = {name: grader.config.get(name) for name in ("pattern", "input_match")}
    for side in ("before", "after"):
        nested = grader.config.get(side)
        if isinstance(nested, dict):
            fields[f"{side}.input_match"] = nested.get("input_match")
    return [
        f"{name}: JavaScript cannot run {construct} or reads it differently"
        for name, value in fields.items()
        if isinstance(value, str)
        for construct in find_unportable(value)
    ]
