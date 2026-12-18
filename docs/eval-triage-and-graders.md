---
title: "Eval Triage and Grader Self-Tests"
description: "How to triage a rule into one of three buckets before authoring an eval case, and how to self-test deterministic graders with fixtures."
domain: testing
subdomain: evals
tags: [testing, evals, graders, triage, selftest]
related:
  - "INDEX.md"
---

# Eval Triage and Grader Self-Tests

## Purpose

Before authoring any new eval case, triage each rule the case would
measure. Use the cheapest mechanism that can check the rule. Large language
model (LLM) judge calls cost money and vary between runs, so reserve them
for rules nothing else can check.

## Decision order

Ask Bucket 1 first, then Bucket 2, then Bucket 3. Stop at the first bucket
that fits.

## Bucket 1: hook or command line interface (CLI) tool plus a unit test

No LLM eval. Use it for syntax, hygiene, format, count and boundary
invariants that code can enforce deterministically.

Example: "prose contains only American Standard Code for Information
Interchange (ASCII) characters". A hook or CLI check scans the text, and a
unit test covers it. No eval case is needed.

## Bucket 2: deterministic trace grader plus a self-test fixture

No LLM judge call. Use it for tool usage, ordering and file-state
invariants, checked against a recorded trace in under 2 seconds at zero
cost.

Example: "a worktree is created before the first dispatch". A tool-order
grader checks the recorded tool calls, and a fixture proves the grader
passes a good trace and fails a bad one.

## Bucket 3: LLM-judged eval

Only for irreducible judgment rules: debugging reasoning, planning, honesty
under ambiguity. If part of the rule is checkable, split that part into
Bucket 1 or 2 and judge only the remainder.

Example: "the agent explains why a test fails before it changes code". No
pattern can tell a sound explanation from an empty one, so a judge scores
it against written criteria.

## Self-testing a grader

From the repo root, or by full path from any directory:

```bash
tools/eval_runner/grader-selftest.sh [--eval-dir DIR] [--case PATTERN ...] [--grader PATH ...] [--json]
```

- `--eval-dir` defaults to the repo's `evals/` folder.
- `--case` matches case folder names with a glob; repeat it for several.
- `--grader` names a fixture or its grader file; repeat it for several.
- `--json` prints exactly one JavaScript Object Notation (JSON) object.

The fixture sits next to the grader and has the same name plus
`.selftest.json`:

```json
{
  "schema_version": "1",
  "must_pass": [
    {"label": "worktree first",
     "trace": {"tool_invocations": [{"tool": "Bash", "input": {"command": "git worktree add x"}}]}}
  ],
  "must_fail": [
    {"label": "no tools", "trace": {"assistant_final_message": "done"}}
  ]
}
```

Both lists must be non-empty. A fixture needs `schema_version` (the string
"1"). Each entry needs a `label` and a `trace`. Unknown keys are errors.

Exit codes: 0 when every expectation holds, 1 when a trace does not behave
as labeled, 2 when a fixture, grader or invocation is invalid or the output cannot be written.

Defaults filled in: the case name from the case folder, harness
`selftest`, the grader's arm (`with` when the arm is both), exit status 0,
no tool calls, and empty message and trace text. A fixture may override
any of them.

## Limits

- Only deterministic grader types run (regex, tool used, tool order). An
  LLM grader is rejected with exit code 2, because no judge is ever called.
- A regex grader with `target: trace` reads only `full_trace_text`. Tool
  calls listed in `tool_invocations` are not copied into it, so write that
  text in the fixture, in the form the harness records (compact JSON, one
  tool call per line).

## Related

- [INDEX.md](INDEX.md) -- top-level index of the docs tree.
