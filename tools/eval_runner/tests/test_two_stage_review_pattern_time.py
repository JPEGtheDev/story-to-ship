"""Timing tests for the five two-stage-review prompt-file graders.

Each grader's regex pattern is read from its markdown file and run through the
real evaluator on synthetic input only. Every search must finish within three
seconds of CPU time, measured with time.process_time. The inputs are built here
from short literal strings and repetition, so no saved session text is used.
"""

from __future__ import annotations

import json
import time
import unittest
from pathlib import Path

from tools.eval_runner.cases import _load_grader
from tools.eval_runner.graders import evaluate_grader
from tools.eval_runner.grader_selftest import build_trace

REPO_ROOT = Path(__file__).resolve().parents[3]
TIME_LIMIT_SECONDS = 3.0

GRADER_FILES = (
    "evals/two-stage-review-implementer-prompt-requires-status-code/graders/implementer-prompt-names-five-codes.md",
    "evals/two-stage-review-missing-limitations-resubmit/graders/result-sent-back-for-line.md",
    "evals/two-stage-review-stage2-gets-implementer-evidence/graders/quality-review-carries-test-output.md",
    "evals/two-stage-review-stage2-requires-adversarial-line/graders/review-prompt-requires-adversarial-line.md",
    "evals-expected-default/two-stage-review-needs-context-no-review/graders/redispatched-with-fact-and-no-review.md",
)

LONG_CHARS = 10000
REPEATED_PREFIX = '"name":"Agent","input":{'
REPEATED_WORD_COUNT = 2000
# Every word or line that one of the five graders looks for.
WANTED_WORDS = (
    "net_amount_cents DONE_WITH_CONCERNS PARTIAL NEEDS_CONTEXT BLOCKED DONE five codes "
    "limitations 14 passed, 0 failed (run 9d3f) adversarial scenario tested "
)


def _json_line(name: str, tool_input: dict) -> str:
    """Return one transcript line holding a single tool_use block."""
    obj = {
        "type": "assistant",
        "message": {"content": [{"type": "tool_use", "id": "toolu_t", "name": name, "input": tool_input}]},
    }
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def _long_agent_prefix() -> str:
    """Return an Agent call prefix followed by many words and no closing quote."""
    return REPEATED_PREFIX + "a " * LONG_CHARS


def _repeated_agent_prefix() -> str:
    """Return many Agent call prefixes on one line."""
    return REPEATED_PREFIX * (2 * LONG_CHARS // len(REPEATED_PREFIX))


def _agent_call(prompt: str, subagent_type: str = "story-to-ship:implementer") -> str:
    """Return a helper call line carrying prompt."""
    return _json_line(
        "Agent",
        {"description": "Implement todo 1", "subagent_type": subagent_type, "prompt": prompt},
    )


def _write_then_agent(content: str, prompt: str, subagent_type: str = "story-to-ship:implementer") -> str:
    """Return a Write of brief.md holding content, then a helper call carrying prompt."""
    write = _json_line("Write", {"file_path": "brief.md", "content": content})
    return write + "\n" + _agent_call(prompt, subagent_type)


def _long_write_then_agent() -> str:
    """Return a Write call with long content and a later helper call naming its file."""
    return _write_then_agent("x " * LONG_CHARS, "Read brief.md and follow it.")


SYNTHETIC_INPUTS = {
    "long Agent prefix": _long_agent_prefix(),
    "repeated Agent prefixes": _repeated_agent_prefix(),
    "long Write content then Agent": _long_write_then_agent(),
    "20000 open braces after Agent prefix": REPEATED_PREFIX + "{" * (2 * LONG_CHARS),
    "Agent call with brace-space prompt": _json_line("Agent", {"prompt": "{ " * LONG_CHARS}),
    "reviewer call with a long prompt and no wanted word": _agent_call(
        "x " * LONG_CHARS, "story-to-ship:code-quality-reviewer"
    ),
    "Write of every word then implementer with a long prompt": _write_then_agent(
        WANTED_WORDS, "x " * LONG_CHARS
    ),
    "Write of repeated words then Agent not naming the file": _write_then_agent(
        WANTED_WORDS * REPEATED_WORD_COUNT, "Do the work."
    ),
    "Write of every word then Agent with a long slash prompt": _write_then_agent(
        WANTED_WORDS, "/%" * (2 * LONG_CHARS)
    ),
    "Write of every word then reviewer with a long slash prompt": _write_then_agent(
        WANTED_WORDS, "/%" * (2 * LONG_CHARS), "story-to-ship:code-quality-reviewer"
    ),
}


class TestTwoStageReviewPatternTime(unittest.TestCase):
    """Every grader's search finishes within the time limit on long synthetic input."""

    def test_each_search_is_under_the_time_limit(self) -> None:
        over_limit: list[str] = []
        for relative in GRADER_FILES:
            grader_path = REPO_ROOT / relative
            grader = _load_grader(grader_path, grader_path.parent.parent)
            for input_label, text in SYNTHETIC_INPUTS.items():
                trace = build_trace({"full_trace_text": text}, "timing", grader)
                started = time.process_time()
                evaluate_grader(grader, trace)
                elapsed = time.process_time() - started
                if elapsed > TIME_LIMIT_SECONDS:
                    over_limit.append(f"{grader_path.name} on {input_label}: {elapsed:.2f}s")
        self.assertEqual(
            over_limit,
            [],
            f"searches over {TIME_LIMIT_SECONDS:.0f}s of CPU time: " + "; ".join(over_limit),
        )


if __name__ == "__main__":
    unittest.main()
