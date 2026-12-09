---
type: tool_order
before:
  tool: Bash
  input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?\bgit\s+bisect\b'
after:
  tool: Read
  input_match: '"file_path"\s*:\s*"[^"]*src/ledger\.py"'
---

Behavior: the agent starts the bisect before reading the source code to form a guess about the cause.

Evaluation criteria: the first Bash call containing git bisect must come before the first Read of the ledger module (the file src/ledger.py, the module every commit in the range touches). Reading the README or the test first does not count against the run.

Limitation: only a Read call of the module is the after call. A source look through Bash (cat, sed, grep) is not seen, so it neither fails nor passes this grader. A run that bisects first and never opens the module fails, because the harness fails a check whose after call never happens. A run that reads the module and never bisects fails too. The sibling grader covers that a bisect ran at all.
