---
title: "Eval Triage and Grader Self-Tests"
description: "How to triage a rule into one of three buckets before authoring an eval case, how to self-test deterministic graders with fixtures, and how to audit the LLM-judged graders."
domain: testing
subdomain: evals
tags: [testing, evals, graders, triage, selftest]
related:
  - "INDEX.md"
  - "eval-grader-roadmap.md"
---

# Eval Triage and Grader Self-Tests

## Triage

Before authoring an eval case, triage each rule it would measure and use
the cheapest mechanism that can check it. Large language model (LLM) judge
calls cost money and vary between runs. Ask Bucket 1 first, then 2, then 3.
A rule that none of the three buckets can check gets no eval case and is
recorded as untested, with the reason.

## Bucket 1: hook or command line interface (CLI) tool plus a unit test

No LLM eval. For syntax, hygiene, format, count and boundary invariants that
code can enforce. Example: "prose contains only American Standard Code for
Information Interchange (ASCII) characters" is a scan plus a unit test.

## Bucket 2: deterministic trace grader plus a self-test fixture

No LLM judge call. For tool usage, ordering and file-state invariants,
checked against a recorded trace in under 2 seconds at zero cost. Example:
"a worktree is created before the first dispatch". A tool-order grader
checks the tool calls, and a fixture proves it passes a good trace and fails
a bad one.

## Bucket 3: LLM-judged eval

Only for irreducible judgment: debugging reasoning, planning, honesty under
ambiguity. Split off any checkable part into Bucket 1 or 2.
Example: "the final reply names a cause that the output quoted in it supports".

## What a judge and a pattern see

With `claude plugin eval`, an `llm` grader whose focus is the trace is shown
only the first 12 and the last 12 messages, so a long session is judged on
part of it. A `regex` grader over the trace sees every message
([plugin evals](https://code.claude.com/docs/en/plugin-evals)).

So grade steps mechanically: `tool_used`, `tool_order`, `file_exists`, or a
regex over the trace anchored to the tool call. `file_exists` counts only files
created during the run, so a file the scaffold created or the run only edited is
invisible to it ([plugin evals](https://code.claude.com/docs/en/plugin-evals)).
An LLM judge reads only the final reply or one written file and never takes the
trace as its focus. The repository's own runner (`tools/eval_runner/graders.py`)
accepts the last message, the trace or one file as an `llm` focus. It does
not support `file_exists`, so it cannot run or self-test that check. A
rule that neither a mechanical check nor such a judge can decide is untested
(see Triage).

## Self-testing a grader

From the repo root, or by full path:

```bash
tools/eval_runner/grader-selftest.sh [--eval-dir DIR] [--case GLOB ...] [--grader PATH ...] [--json]
```

`--eval-dir` defaults to `evals/`. `--case` globs case folder
names and `--grader` names a fixture or grader file; both repeat. `--json`
prints one JavaScript Object Notation (JSON) object.

The fixture sits beside the grader as `<grader>.selftest.json`:

```json
{"schema_version": "1",
 "must_pass": [{"label": "worktree first", "trace": {"tool_invocations":
   [{"tool": "Bash", "input": {"command": "git worktree add x"}}]}}],
 "must_fail": [{"label": "no tools",
   "trace": {"assistant_final_message": "done"}}]}
```

Both lists are non-empty, `schema_version` is the string "1", and each entry
needs a `label` and a `trace`. Unknown keys are errors. A trace may carry
`workspace_snapshot`: `{"files": {"path": "text"}}`, read by `source: file`
graders; a mistyped key reads as a missing file.

Exit codes: 0 when every expectation holds, 1 when a trace does not behave
as labeled, 2 when a fixture, grader or invocation is invalid or the output
cannot be written.

The self-test also reads the patterns of every grader in the selected case
folders, with or without a fixture; with `--grader` it reads the named graders
only. A grader with no fixture that cannot be loaded is an error. In `pattern`, in
`input_match`, and in the `input_match` under `before` and `after`, these
constructs are refused with exit 2, because JavaScript cannot run them or reads
them differently. Write the replacement instead:

| Refused | Write |
|---------|-------|
| `\Z`, `\z` | `(?![\s\S])` |
| `\A` | `^`, or `(?<![\s\S])` when the flags hold `m` |
| Atomic group `(?>X)` | `(?=(X))\N`, where `N` is the group number |
| Possessive repeat such as `X++` | `(?=(X+))\N`, with the repeat inside the group |
| Unscoped flags such as `(?i)` | A scoped group such as `(?i:...)`, or, for `pattern` only, the grader's flags |
| `(?P<name>` | A plain group (Python does not accept `(?<name>`) |

A scoped group may use only the letters `i`, `m` and `s`. A new group shifts
the numbers of the groups after it, so renumber later backreferences. A
`(?=(X))\N` group inside a repeat that runs once per character can overflow the
JavaScript stack on a long trace; keep such groups out of that loop.

Defaults: case folder name, harness `selftest`, the grader's arm (`with` for
both), exit status 0, no tool calls, empty message and trace text.

## Auditing the LLM-judged graders

Every grader whose front matter has `type: llm`, under `evals/` and
`evals-expected-default/`, has one row in the tab-separated values (TSV)
files under `tools/eval_runner/audit-data/`. The audit reports these
finding kinds: `bad-row`, `duplicate`, `missing-file`, `no-decision`,
`not-llm`, `still-llm`, `unclassified`, `unparseable` and `unreadable`.

In `<case>/graders` the audit reads the `*.md` entries directly inside, one
level, as the runner does; files in its subfolders are skipped. A `.md` file
there is `unparseable`, whatever kind of grader it is, when it has an invalid
UTF-8 byte anywhere (header or body), when the runner's parser rejects its
header (an oversized number or very deep nesting included), or when its `type`
is missing, not text or not one the runner supports. Such a file counts toward
no total. Elsewhere in a case folder that is not a link (linked subfolders are
not searched there), and among the files at the top of an eval folder, any file
with a `type: llm` header counts as a grader too. There, a `.md` file below a
deeper folder named `graders` is also `unparseable` for the reasons above.

`unreadable` covers a file that cannot be read, a folder, dangling link or
named pipe named `*.md` in `graders`, a `graders` entry that is not a folder,
and a folder that cannot be listed. In a `graders` folder that cannot be
searched, each `*.md` entry is `unreadable`; elsewhere, an entry that cannot be
inspected is skipped.

Linked case folders (their `graders` entry only) and linked `graders` folders
are scanned. A row is a `bad-row` when it is malformed, crosses a symbolic
link, or names a file below a `graders` subfolder or a non-`.md` file directly
in `graders`. So an llm grader reached through a link is `unclassified` without
a row and `bad-row` with one: it can never audit clean. A dangling `*.md` link
with a row gets only the `bad-row`, not `unreadable`. An audit file that cannot
be read exits 2 and prints an error instead of a finding.

```bash
tools/eval_runner/grader-audit.sh [--repo-root DIR] [--audit-dir DIR] [--summary]
```

An audit data file's header names either six columns (`path`, `category`,
`skill_area`, `replacement`, `reason`, `status`) or ten, and each row has six
or ten fields. Category 1 converts directly to a regex, `tool_used` or
`tool_order` grader. Category 2 needs a new primitive. Category 3 is truly
semantic. Status is `llm` (still judged) or `converted`. A converted grader
keeps its row, with status `converted`.

The four added columns, named `step`, `decision`, `detail` and `cut` in exactly
that order in the header, record a decision. `step` says what is checked and
must not be empty or `-`. `decision` and `detail` go together:

- `mechanical`: `detail` starts with `tool_used: `, `tool_order: `,
  `file_exists: ` or `regex: ` and names the check.
- `judge`: `detail` starts with `reply: ` or `file `.
- `remove`: `detail` is any text.

`untested` is not a `decision` value. To record in a row that a rule is
untested, use `remove` with a `detail` that starts with `untested: `. Other
`remove` rows in the data do not start that way: they say that another check
covers the grader, and some also name an untested remainder.

A `detail` or the value after its start must not be empty or `-`. `cut` is a
note on what saved runs show about the judge seeing a cut session; the audit
does not check its meaning, but like every field it must be ASCII. In a `cut`
note, `with` counts runs with the plugin and `without` counts runs without it.
A result folder name in a `cut` note, such as `eval-archive` or
`s555-results`, is a local folder of past runs that is not in this repository.

An `llm` grader with `focus: trace` needs such a decision in its row. Without
one the audit prints `FINDING no-decision: <path>` and exits 1. The exception is
a grader that has a row and is reached through a symbolic link: that row is a
`bad-row`, the audit reports only the `bad-row`, and it exits 1. An `llm` grader
on the reply or a file gets no such finding, nor does a regex with
`target: trace`. The rules for `step`, `decision` and `detail` are enforced
only for `llm` trace graders.

A `mechanical` decision only records the check. Write the pattern and its
self-test fixtures when you convert the grader, except for `file_exists`,
which the runner cannot run. A converted check is never looser than the judge
it replaces. If it would be, use a judge on the final reply or one file when
that text can decide the rule; record the rule as untested only when neither
kind of check can decide it.

The last output line is `graders: N; classified: C; category 1: a; category 2:
b; category 3: c; unclassified: u`. `--summary` replaces the findings with a
per-skill-area table. Its savings columns show the judge calls per run that
conversion saves: 3 per grader, for category 1 and category 2, including
graders already converted. `--summary` still exits 1 when there are findings.

Exit codes: 0 no findings, 1 findings, 2 bad usage or unreadable input.

## Limits

The limits below apply to the self-test only, not to the audit. For the
conversion plan, see [eval-grader-roadmap.md](eval-grader-roadmap.md).

- Only deterministic graders run (regex, tool used, tool order); an LLM
  grader exits 2.
- A regex grader with `target: trace` reads only `full_trace_text`. Tool
  calls in `tool_invocations` are not copied into it, so write that text in
  the fixture, in the form the harness records (compact JSON, one tool call
  per line).

## Related

- [INDEX.md](INDEX.md) -- top-level index of the docs tree.
- [eval-grader-roadmap.md](eval-grader-roadmap.md) -- plan for converting
  LLM-judged graders to deterministic checks.
