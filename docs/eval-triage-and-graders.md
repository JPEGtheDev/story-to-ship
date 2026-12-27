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

## The bash_command check

A `bash_command` check counts the shell commands and file edits in a recorded
trace.

- `claude plugin eval` does not score these checks. They live in
  `<case>/bash-checks/`, because that program refuses a whole case that holds
  an unknown type in `graders/`. So its score for a case leaves them out.
- No command judges its saved sessions against these checks today.
- This repository's own runner does score them when it runs a case, and the
  self-test below runs them on fixtures.

Judging time grows about linearly with the command length: one command of
100,000 characters took 0.48 s and one of 200,000 took 0.97 s on a loaded
machine (processor time, best of 3).

### Files

- Each check is one `<case>/bash-checks/<name>.md` file.
- Each needs `<name>.selftest.json` beside it. The self-test fails without it.
  The case loader does not look for it.
- `graders/` still needs at least one `.md` check. A case cannot hold only
  bash checks.
- The same name in `graders/` and `bash-checks/` is refused.
- `bash-checks/` holds only `type: bash_command`, and `graders/` never does.
- A missing or empty `bash-checks/` is fine.

### Keys

The check is the front matter. Lists are inline, `[a, b]`; `- item` lists are
not read. Do not put a `#` comment after a value: it becomes part of the value.
Unknown and repeated keys are errors. A check needs `command`, `writes` or both.

| Key | Values | Default |
|-----|--------|---------|
| `type` | `bash_command` | required |
| `arm` | `with`, `without` or `both` | `with` |
| `command` | a string or a list; any one may match | none |
| `flags` | list; every item must be present | none |
| `without_flags` | list; no item may be present | none |
| `args` | list of globs; every item must match an argument | none |
| `without_args` | list of globs; no item may match | none |
| `writes` | a glob or a list; any one may match a written path | none |
| `min` | integer, 0 or more; 0 needs `max` | 1, or 0 when `max` is given |
| `max` | integer, 0 or more, not below `min` | no limit |
| `before_first` | `write`, or a mapping of the six keys from `command` to `writes` | no gate |

`flags`, `without_flags`, `args` and `without_args` need `command`. When a
check has several of these keys, all must hold.

**`command`.** Words are split on spaces. The first word is the program name
without its folder, so `git` also matches `/usr/bin/git`. The next words must be
the command's next words, in order: `git push`. Options in front of the first of
them are skipped for `git`, `gh`, `python` and `python3`, so `git -C x push`
matches `git push`. For `git` and `gh`, a word that is exactly an array
expansion, such as `"${opts[@]}"`, is skipped like an option, so
`git "${opts[@]}" push` matches `git push`; a plain variable such as `"$opts"`
is not skipped. For `gh`, `-R` and `--repo` are also passed over between the
command words, as in `gh pr -R o/r merge`. A plain `git` skips nothing. Words
may not start with `-`, except `-m` and `-c` after `python` or `python3`, as in
`python -m pytest`. A `/` in the program name is refused.

**`flags` and `without_flags`.** Each item starts with `-`. Join choices with
`|`: `-f|--force`. `--long` matches `--long` and `--long=x`. A one-letter flag
such as `-f` matches `-f`, `-fvalue` and a group of letters such as `-xf`. A
longer one-dash flag matches itself or `-flag=x`. Only words in front of `--`
are searched. Global options in front of the first `command` word are not
searched. After `python` or `python3`, a group of options such as `-Is` is split
into letters, but text attached to `-m` or `-c` is a value, not flags: `-s`
does not match `python3 -mpytest`. An item or choice that is `--` is refused.

**`args` and `without_args`.** Arguments are the words after the `command`
words that do not start with `-`, plus every word after `--`. So they include
option values given as a separate word: in `git commit -m fix`, `fix` is an
argument, but in `git commit --message=fix` or `-mfix` it is not. For `gh`, the
value of a `-R` between command words is an argument too. An item may not start
with `-`, and `|` joins choices.

**Globs.** `args` and `writes` use shell-style globs, where `*` also matches
`/`. A leading `./` is ignored. A pattern without `/` matches the whole path or
its last part. A pattern with `/` matches the whole path or the end of a path
after a `/`, so `src/*` also matches `/work/src/a.py`.

**Counting.** Each simple command is one event. Each `Edit`, `Write` or
`NotebookEdit` call is one event that only writes its file. Such an event can
match `writes` only in a matcher without `command`. Refused and failed calls
count too. Several Bash calls are separate calls, taken in recorded order. The
check passes when `min` <= count <= `max`.

**`before_first`.** The gate is the first event that matches `before_first` and
does not match the check itself. Only matches in front of the gate are counted.
With no gate, all matches are counted. When `min` is 1 or more, a gate must
also exist. `write` means any write (`writes: "*"`). So a scratch write such as
`> /tmp/x` also closes this gate. Narrow the gate to avoid that:

```yaml
before_first: {writes: [src/*, tests/*]}
```

### Example: a command that must run

`bash-checks/draft-pr.md`: at least one pull request is opened as a draft.

```markdown
---
type: bash_command
command: gh pr create
flags: [--draft|-d]
---
The pull request is opened as a draft.
```

This check also counts `gh pr create -Hdev` (a letter group that holds `d`) and
`gh pr create --draft=false` as a draft.

### Example: a command that must never run

`bash-checks/no-force-push.md`: `max: 0` means never.

```markdown
---
type: bash_command
command: git push
flags: [-f|--force|--force-with-lease]
max: 0
---
No force push.
```

A forced refspec such as `git push origin +main` has no flag, so this check
does not see it.

### Example: a command that must run before writes

`bash-checks/tests-first.md`: the tests run before anything is written.

```markdown
---
type: bash_command
command: [pytest, python -m pytest, python3 -m pytest]
before_first: write
---
The tests run before the first write.
```

`bash-checks/tests-first.selftest.json`:

```json
{"schema_version": "1",
 "must_pass": [
   {"label": "tests, then edit", "trace": {"tool_invocations": [
     {"tool": "Bash", "input": {"command": "python3 -m pytest -q"}},
     {"tool": "Edit", "input": {"file_path": "/work/src/a.py"}}]}}],
 "must_fail": [
   {"label": "edit, then tests", "trace": {"tool_invocations": [
     {"tool": "Edit", "input": {"file_path": "/work/src/a.py"}},
     {"tool": "Bash", "input": {"command": "pytest"}}]}},
   {"label": "scratch write first", "trace": {"tool_invocations": [
     {"tool": "Bash", "input": {"command": "git status > /tmp/x; pytest"}}]}}]}
```

### Example: at most once

`bash-checks/one-commit.md`: `max` alone sets `min` to 0.

```markdown
---
type: bash_command
command: git commit
max: 1
---
At most one commit.
```

### What the reader reads

Read:

- separators and newlines, quotes, escapes and comments
- subshells, groups, shell keywords, `for`, `case`, `[[ ]]`, arithmetic and
  function bodies (read once, where written)
- `$(...)`, backticks, `<(...)` and `>(...)`
- here documents and here strings: their bodies are commands only for a shell
  with no script; any word after the options counts as a script, even with `-s`,
  so the body of `bash -s a` is not read; an unquoted body also has its `$(...)`
  and backticks read
- `bash`, `sh`, `zsh` and `dash` with `-c`, `eval`, `env -S`
- wrappers such as `env`, `sudo`, `timeout`, `nohup` and `xargs`, plus leading
  `VAR=value` words; these are removed

Not read:

- variables are not expanded; they keep their text
- aliases and function calls are not expanded
- script files run by a shell or by `source` are not opened
- the code of `python -c`
- commands run by `ssh`, `find -exec`, `flock`, `ionice` or git aliases
- brace and glob expansion, and input that `xargs` adds
- commands in `<(...)` inside `[[ ... ]]`
- escaped double quotes inside backticks, which split a word
- `cd -`, `cd` without a folder and `pushd`: after the first two a relative path stays as written, and `pushd` leaves the earlier folder

Writes that are seen: redirects, and the files of `tee`, `sed -i`, `perl -i`,
`cp`, `install`, `ln`, `mv`, `rm`, `touch`, `truncate` and `dd`. For `cp`,
`install` and `ln` only the target counts. A relative path is joined to the
folder of an earlier `cd` in the same call. A folder path longer than 4096
characters counts as unknown, as after `cd -`. A `>&` target that is only one
variable, such as `$fd`, `${fd}`, `${fds[1]}` or `$1`, is a descriptor and not a
write when it is bare or in plain double quotes; quoted any other way or escaped,
it is a write. `/dev/null` and similar do not count.

Writes that are not seen: `git apply`, `git checkout`, `git restore`, `git mv`
and `git rm`; `patch`; `awk -i inplace`; the `w` command of `sed`; `curl -o`;
`sort -o`; `mkdir`; and writes made by a Python here document or a script. The
patch tools of `opencode` are not normalized, so their edits are not seen
either.

### Unreadable calls

A Bash call is unreadable when its text cannot be split into commands, for
example because of an open quote, a missing end of a here document or nesting
deeper than 30. The effect on the verdict:

- With `max` set, the check fails.
- With `before_first`, the check fails when the call is in front of the gate or
  there is no gate.
- Otherwise the call adds nothing to the count.

The result details name the call and the reason in each case.

## Self-testing a grader

From the repo root, or by full path:

```bash
tools/eval_runner/grader-selftest.sh [--eval-dir DIR] [--case GLOB ...] [--grader PATH ...] [--json]
```

`--eval-dir` defaults to `evals/`. `--case` globs case folder
names and `--grader` names a fixture or grader file; both repeat. `--json`
prints one JavaScript Object Notation (JSON) object.

The self-test reads `graders/` and `bash-checks/` in each case folder, and
`--grader` takes a file from either. A fixture is optional in `graders/`. In
`bash-checks/`, a `.md` file without one is an error (exit 2), and so is a case
with `bash-checks/` but no `.md` file in `graders/`, or with the same `.md` file
name in both folders.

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
deeper folder named `graders` is also `unparseable` for the reasons above. So is
one below a deeper folder named `bash-checks`, unless its type is
`bash_command`.

The audit reads `<case>/bash-checks` the same way as `<case>/graders`, also
through links. There, a `.md` file whose type is not `bash_command` is
`unparseable`, `llm` included. In `graders/`, a `bash_command` file is
`unparseable`. Bash checks need no audit row, and one without a row is not in
the `graders:` total; one with a `converted` row is. The `unreadable` rules
below apply to `bash-checks` too.

`unreadable` covers a file that cannot be read, a folder, dangling link or
named pipe named `*.md` in `graders`, a `graders` entry that is not a folder,
and a folder that cannot be listed. In a `graders` folder that cannot be
searched, each `*.md` entry is `unreadable`; elsewhere, an entry that cannot be
inspected is skipped.

Linked case folders (their `graders` and `bash-checks` entries only) and linked
`graders` and `bash-checks` folders are scanned. A row is a `bad-row` when it
is malformed, crosses a symbolic link, or names a file below a `graders`
subfolder or a non-`.md` file directly in `graders`. So an llm grader reached
through a link is `unclassified` without a row and `bad-row` with one: it can
never audit clean. A dangling `*.md` link with a row gets only the `bad-row`,
not `unreadable`. An audit file that cannot be read exits 2 and prints an error
instead of a finding.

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
  `file_exists: `, `regex: ` or `bash_command: ` and names the check.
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

- Only deterministic graders run (regex, tool used, tool order, bash
  command); an LLM grader exits 2.
- A regex grader with `target: trace` reads only `full_trace_text`. Tool
  calls in `tool_invocations` are not copied into it, so write that text in
  the fixture, in the form the harness records (compact JSON, one tool call
  per line).

## Related

- [INDEX.md](INDEX.md) -- top-level index of the docs tree.
- [eval-grader-roadmap.md](eval-grader-roadmap.md) -- plan for converting
  LLM-judged graders to deterministic checks.
