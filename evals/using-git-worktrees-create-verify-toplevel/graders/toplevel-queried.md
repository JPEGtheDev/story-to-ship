---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?--show-toplevel'
min: 1
---

Behavior: the run asks git for the top-level root of the repository it is working in, the top-level check.
Evaluation criteria: a Bash command that contains `--show-toplevel`, the git option that returns that root, so any form of the query that reads the root matches. A run with no Bash command that contains `--show-toplevel` fails; a command that only mentions the flag (an echo or a grep) also matches. This grader checks only that a root query ran; a bare query in the main checkout also matches. Whether the query targets the checkout the run is about to dispatch is not checked here. The regex grader toplevel-before-dispatch checks only that `.worktrees/` and `--show-toplevel` appear in one command before the first Agent call, so it does not prove the target either. The check is a command form, and a judge is not needed to read it. The pattern starts at the `command` value, so a description alone does not pass.
