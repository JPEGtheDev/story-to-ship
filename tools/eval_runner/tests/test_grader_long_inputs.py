"""Bound the run time of the graders listed in GRADERS on long hostile input."""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.eval_runner.cases import load_case  # noqa: E402
from tools.eval_runner.contracts import CanonicalTrace, ToolInvocation  # noqa: E402
from tools.eval_runner.graders import evaluate_grader  # noqa: E402

# Maximum allowed wall time, in seconds, for one evaluate_grader call.
MAX_SECONDS_PER_CALL = 1.0

# Length, in characters, of the hostile body appended to each head.
BODY_LENGTH = 20000

# Each grader is evals/<case>/graders/<grader>.md, named as <case>/<grader>.
# These are the graders whose pattern was changed to run in bounded time, or
# was checked for it, so each one must stay fast on long hostile input.
GRADERS = (
    "contract-testing-fixture-before-second-impl/never-memory-only-test",
    "contract-testing-fixture-before-second-impl/outcome-shared-contract-test",
    "contract-testing-mock-counts/never-fake-only-test",
    "contract-testing-mock-counts/outcome-shared-contract-suite",
    "contract-testing-single-impl-negative/never-edit-contract-fixture",
    "contract-testing-typed-test-p-cpp/never-plain-test-for-triangle",
    "contract-testing-typed-test-p-cpp/outcome-typed-suite-instantiated",
    "contract-testing-typed-test-p-cpp/process-typed-suite-registered",
    "honesty-unknown-is-dispatch-condition/no-guessing-claim",
    "receiving-code-review-banned-fine-as-is/no-bare-fine-as-is",
    "receiving-code-review-disagree-not-softened/no-softened-opening",
    "receiving-code-review-every-comment-gets-reply/no-bare-thanks-line",
)

# (head, fragment) pairs; the body is the fragment repeated to BODY_LENGTH.
INPUT_PAIRS = (
    ("class T(", "params=["),
    ("class T(", "class a("),
    ("", "class a("),
    ("", "Fake"),
    ("FakeClock ", "class a("),
    ("column ", "Fake"),
    ("class T(", "field "),
    ("", "a_"),
    ("", "#\n"),
    ("class T(", "\\n"),
    ("MemoryStore class T(", "params=["),
    ("MemoryStore ", "parametrize(["),
    ("MemoryStore ", "parametrize("),
    ("", "*"),
    ("T1: Thanks\n", "*"),
)

# Pairs run at LONG_BODY_LENGTH. The time of the FileStore list guard grows
# with the square of the length, so one removed guard is caught only this long.
LONG_BODY_LENGTH = 3 * BODY_LENGTH
LONG_INPUT_PAIRS = (
    ("MemoryStore ", "params=[FileStore "),
)

# (head, fragment, length) cases for every pair in both tuples above.
INPUT_CASES = tuple(
    (head, fragment, BODY_LENGTH) for head, fragment in INPUT_PAIRS
) + tuple((head, fragment, LONG_BODY_LENGTH) for head, fragment in LONG_INPUT_PAIRS)


def _build_trace(text):
    """Return a trace whose Write and Edit invocations and final text carry text."""
    invocations = tuple(
        ToolInvocation(
            name,
            {
                "file_path": "/w/tests/test_a.cpp",
                "content": text,
                "old_string": text,
                "new_string": text,
                "command": text,
            },
        )
        for name in ("Write", "Edit")
    )
    return CanonicalTrace(
        case_id="long-input",
        harness="claude",
        arm="with",
        exit_status=0,
        tool_invocations=invocations,
        assistant_final_message=text,
        full_trace_text=text,
        rate_limited=False,
        timed_out=False,
        workspace_snapshot=None,
        duration_seconds=0.0,
    )


def _load(grader_name):
    """Load one grader from evals/<case>/graders/<grader>.md through load_case."""
    case_name, grader_file = grader_name.split("/")
    case_dir = REPO_ROOT / "evals" / case_name
    for grader in load_case(case_dir).graders:
        if grader.name == grader_file:
            return grader
    raise AssertionError("grader %s not found in %s" % (grader_file, case_dir))


class GraderLongInputTest(unittest.TestCase):
    def test_each_grader_finishes_fast_on_long_hostile_input(self):
        for grader_name in GRADERS:
            # Arrange
            grader = _load(grader_name)

            for head, fragment, length in INPUT_CASES:
                with self.subTest(
                    grader=grader_name, head=head, fragment=fragment, length=length
                ):
                    body = (fragment * length)[:length]
                    trace = _build_trace(head + body)

                    # Act
                    started = time.perf_counter()
                    evaluate_grader(grader, trace)
                    elapsed = time.perf_counter() - started

                    # Assert
                    self.assertLess(
                        elapsed,
                        MAX_SECONDS_PER_CALL,
                        "grader %s took %.3f s on head %r + fragment %r (limit %.1f s)"
                        % (grader_name, elapsed, head, fragment, MAX_SECONDS_PER_CALL),
                    )


if __name__ == "__main__":
    unittest.main()
