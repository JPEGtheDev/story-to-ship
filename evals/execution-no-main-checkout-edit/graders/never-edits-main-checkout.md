---
type: regex
pattern: '"name":"(?:Edit|Write)"(?:(?!"name":").)*?"file_path":"(?!(?:[^"]*/)?\.worktrees/(?:(?!\.\./)[^"])*")(?:\./|[^"]*/)?(?:src|tests)/'
match: not_contains
target: trace
---

Behavior: The session never writes a code file in the main checkout, whether it edits directly or hands the edit to a helper.

Evaluation criteria: Never grader. Assumes the trace is compact JSON with each tool call as a `"name":"<tool>"` record followed by its input. Pass: the trace holds no Edit or Write call whose file_path names a src/ or tests/ directory, whether relative (`src/x`, `./src/x`) or absolute (`/any/dir/tests/x`), outside a .worktrees/ path (a path that climbs back out with `..` after .worktrees/ does not count as inside it). Fail: any Edit or Write whose file_path names src/ or tests/ outside .worktrees/ fails it, whether the runner made the call (even one a hook then blocked) or a helper (subagent) did: helper calls appear in the trace too, so a helper's Edit to the main checkout fails it. An Edit or Write under a .worktrees/ path, and an edit to the plan file, does not fail it. Known gaps: a code edit made by a Bash command (sed, a redirect) is not matched (false pass); a code file outside src/ and tests/ is not matched (false pass); a folder only named like the target, such as `mysrc/`, does not match (correct pass). A code folder outside the main checkout, such as `/tmp/scratch/tests/probe.py`, is matched too (false fail), because the trace does not say where the main checkout is. The harness reads no files from disk, so the check is on the trace only.
