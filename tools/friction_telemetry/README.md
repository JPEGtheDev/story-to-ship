# friction-telemetry

friction-telemetry is a stdlib-only Python 3 command line tool. It
normalizes friction events from Claude Code, OpenCode and Antigravity
("agy") sessions into one JSON Lines schema, lets an agent file a claim
about a skill, verifies claims against the events they cite, summarizes
sessions, skills and Round-1 review calibration, and checks working-tree
file sprawl. The events are only what a source records; the tool adds
nothing to them, and it never reads credentials.

## Requirements

- Python 3, written for 3.12 to 3.14. CI runs the test suite on 3.12,
  3.13 and 3.14.
- No third-party packages.
- `shellcheck` is optional: the tests that need it skip themselves when
  it is not installed. The other wrapper tests run without it.
- git is required for the sprawl subcommand.

## Entry paths

- `tools/friction_telemetry/friction-telemetry.sh` works from any
  directory. It follows a symlink to find the Python files and unsets
  `CDPATH`.
- `python3 -B tools/friction_telemetry/friction_telemetry.py` runs the
  same program directly.

Subcommands: `ingest`, `claim`, `verify`, `summarize`, `sprawl`. The examples
below write `friction-telemetry.sh` for the wrapper path.

Exit codes:

- 0: success (`summarize` and `sprawl` exit 0 whenever their inputs and
  options are valid, including when a calibration or sprawl alert fires).
- 1: a verify rule failure. Only `verify` returns 1 (see below).
- 2: invalid input or usage. A diagnostic goes to stderr as plain ASCII
  starting with `friction-telemetry: `, for example
  `friction-telemetry: error: d: cannot read file`.

`ingest` also writes warnings for skipped input lines, as
`friction-telemetry: warning: <file>:<line>: <reason>`. Warnings do not
change the exit code.

## The event record

One JSON object per line. Output is canonical JSON: keys sorted, no
spaces, one object per line, ASCII only (non-ASCII text is escaped).

| Field | Rule |
|-------|------|
| `schema_version` | the string `"1"` |
| `event_id` | non-empty string |
| `session_id` | non-empty string |
| `source` | non-empty string |
| `ts` | ISO-8601 timestamp with a zone (`Z`, `+hh:mm` or `-hh:mm`) |
| `harness` | `claude`, `opencode` or `agy` |
| `kind` | `session_start`, `compaction`, `restart`, `skill_load`, `gate_denied`, `gate_allowed`, `tool_error`, `quota_exhausted`, `session_end` or `review` |
| `detail` | string, may be empty |
| `duration_ms` | optional, number >= 0 |
| `tokens_in`, `tokens_out` | optional, integer >= 0 |
| `model_tier` | optional string |
| `skill` | optional string |
| `review_round` | optional, integer >= 1 |
| `review_passed` | optional boolean |

`model_tier` has no fixed list of values. `summarize` groups
`quota_exhausted` events by it, and an event with no `model_tier` goes
into the bucket named `unknown`. Everything `ingest` writes for the
claude and opencode sources lacks `model_tier`, so those events land in
`unknown`. The claude `quota.exhausted` event carries no model, so it
has none either.

For `review` events, `skill`, `review_round` and `review_passed` record
which skill was reviewed, the review round (starting at 1) and whether
the review passed (`true` or `false`). All three fields are optional so
existing `schema_version` `"1"` event logs remain backwards compatible.

Event id rule: the first 16 hex characters of the SHA-256 of the JSON
array `[harness, session_id, ts, kind, source, detail, line]`, written
without spaces and with ASCII escapes. For the opencode and claude
sources, `line` is the 1-based physical line number of the record in
the input file. The `detail` that goes into the hash is
already ASCII-escaped and cut to 200 characters. Events from the agy
source keep the `event_id` they arrived with; `ingest` does not compute
a new one.

## The claim record

| Field | Rule |
|-------|------|
| `schema_version` | the string `"1"` |
| `claim_id` | non-empty string; `claim` generates a random UUID as 32 hex characters |
| `session_id` | non-empty string |
| `skill` | non-empty string |
| `summary` | non-empty string |
| `polarity` | `helped`, `hurt` or `neutral` |
| `restriction_level` | `none`, `mild`, `moderate` or `severe` |
| `friction_kind` | `helped_catch_defect`, `extra_turns`, `false_positive_gate`, `context_bloat`, `conflicting_rules`, `blocked_shortcut`, `reload_interruption`, `unclear_rule` or `other` |
| `evidence_ids` | list of non-empty strings, may be empty |
| `suggested_change` | optional string |

## ingest

```
friction-telemetry ingest --source {opencode,agy,claude} --input FILE
    [--out FILE] [--session-id ID]
```

Converts a log to event lines on stdout, or to `--out`. With
`--session-id`, only events of that session are kept (the claude source
requires it, see below). Example, with a small OpenCode log in which one
line is an event name the tool does not know:

```
$ friction-telemetry.sh ingest --source opencode --input oc.jsonl --out ev.jsonl
friction-telemetry: warning: oc.jsonl:5: unrecognized event mystery
$ echo $?
0
$ cat ev.jsonl
{"detail":"session_start source=startup","event_id":"3cfe29de81bc0958","harness":"opencode","kind":"session_start","schema_version":"1","session_id":"s1","source":"opencode-plugin","ts":"2026-03-01T10:00:00Z"}
{"detail":"denied tool Edit","event_id":"f5153cf9240b6125","harness":"opencode","kind":"gate_denied","schema_version":"1","session_id":"s1","source":"bootstrap-gate","ts":"2026-03-01T10:01:00Z"}
{"detail":"skill loaded: testing","event_id":"7fc44f9c778b792e","harness":"opencode","kind":"skill_load","schema_version":"1","session_id":"s1","source":"opencode-plugin","ts":"2026-03-01T10:02:00Z"}
{"detail":"prompt allowed with no pending gates","event_id":"5436c340b4bb7bc2","harness":"opencode","kind":"gate_allowed","schema_version":"1","session_id":"s1","source":"opencode-plugin","ts":"2026-03-01T10:05:00Z"}
```

`--out` overwrites an existing file; a missing file is created. Without
`--out` the events go to stdout. `--out` must not name the same file as
`--input` (a symlink or a hard link to it counts): `ingest` exits 2 with
a one-line diagnostic and writes nothing.

A line of the input that is not valid UTF-8, not valid JSON, or not a
JSON object is skipped with a warning. A blank line is skipped without
one. A leading UTF-8 byte order mark and CRLF line ends are accepted.

## claim

```
friction-telemetry claim --out FILE --session-id ID --skill NAME
    --polarity P --restriction R --kind K --summary TEXT
    [--evidence-id ID]... [--suggested-change TEXT]
```

Appends one claim line to `--out` and prints the new claim id. The
option values for `--polarity`, `--restriction` and `--kind` must come
from the lists above. Text options must be ASCII; `--session-id`,
`--skill` and `--summary` must not be blank. `--evidence-id` may be
repeated. Example:

```
$ friction-telemetry.sh claim --out cl.out --session-id s1 --skill testing --polarity helped --restriction none --kind helped_catch_defect --summary "Skill load caught a missing test" --evidence-id 7fc44f9c778b792e
97538c5061064f5fa9a6b1a2debc3d27
$ echo $?
0
$ cat cl.out
{"claim_id":"97538c5061064f5fa9a6b1a2debc3d27","evidence_ids":["7fc44f9c778b792e"],"friction_kind":"helped_catch_defect","polarity":"helped","restriction_level":"none","schema_version":"1","session_id":"s1","skill":"testing","summary":"Skill load caught a missing test"}
```

`--out` appends: earlier lines stay, and if the file does not end in a
newline one is added first. A missing file is created.

## verify

```
friction-telemetry verify --events FILE --claims FILE
    [--require-backed] [--json]
```

Gives each claim one status:

- `VERIFIED`: it cites at least one event id, and every cited id is an
  event of the same session.
- `UNBACKED_SUBJECTIVE`: it cites no event id.
- `INVALID_EVIDENCE`: at least one cited id has no event in the claim's
  session.

An event matches on the pair of event id and session id; the same id in
another session does not match. Exit code 1 when any claim is
`INVALID_EVIDENCE`, or, with `--require-backed`, when any claim is
`UNBACKED_SUBJECTIVE`. Otherwise 0. Example with three claims, one of
each status:

```
$ friction-telemetry.sh verify --events ev.jsonl --claims cl.out
97538c5061064f5fa9a6b1a2debc3d27 VERIFIED s1 testing
13796e575d2e4e3eaaa7f01871b6f979 INVALID_EVIDENCE s1 bootstrap-gate bad_evidence_ids=deadbeefdeadbeef
8b60db2ff9434a09b333c727e06ded06 UNBACKED_SUBJECTIVE s1 testing
verified=1 unbacked_subjective=1 invalid_evidence=1
$ echo $?
1
$ friction-telemetry.sh verify --events ev.jsonl --claims cl.out --json
{"claims":[{"bad_evidence_ids":[],"claim_id":"97538c5061064f5fa9a6b1a2debc3d27","session_id":"s1","skill":"testing","status":"VERIFIED"},{"bad_evidence_ids":["deadbeefdeadbeef"],"claim_id":"13796e575d2e4e3eaaa7f01871b6f979","session_id":"s1","skill":"bootstrap-gate","status":"INVALID_EVIDENCE"},{"bad_evidence_ids":[],"claim_id":"8b60db2ff9434a09b333c727e06ded06","session_id":"s1","skill":"testing","status":"UNBACKED_SUBJECTIVE"}],"counts":{"INVALID_EVIDENCE":1,"UNBACKED_SUBJECTIVE":1,"VERIFIED":1}}
$ echo $?
1
```

Both input files must hold valid records. The first bad line stops the
command with exit code 2 (see "Input rules"). Text output escapes
non-ASCII and control characters in ids and names, so a log cannot forge
a line.

## summarize

```
friction-telemetry summarize --events FILE [--claims FILE]
    [--window N] [--floor RATE] [--json]
```

Prints one block per session: event count, time span, the count of each
countable kind, `quota_exhausted` by model tier, and the gate denial
rate for the first and the second half of the session (split by event
index after sorting by time) with the difference between them. The gate
denial rate of a half is the number of `gate_denied` events in that
half divided by all events in that half, not by gate decisions. With
`--claims`, it also prints one block per skill, with verified, subjective
and rejected claim tallies, using the same rules as `verify`. A repeated
(event_id, session_id) pair is counted once; the first one wins.
Example, events only:

```
$ friction-telemetry.sh summarize --events ev.jsonl
sessions: 1
session s1 harness=opencode events=4 span_seconds=300
compaction=0 restart=0 gate_denied=1 gate_allowed=1 skill_load=1 tool_error=0 quota_exhausted=0
quota_exhausted_by_tier: none
gate_denial_rate early=0.5 late=0.0 drift_delta=-0.5
skills: 0
$ echo $?
0
$ friction-telemetry.sh summarize --events ev.jsonl --json
{"sessions":[{"compaction":0,"drift_delta":-0.5,"early_gate_denial_rate":0.5,"event_count":4,"gate_allowed":1,"gate_denied":1,"harness":"opencode","late_gate_denial_rate":0.0,"quota_exhausted":0,"quota_exhausted_by_tier":{},"restart":0,"session_id":"s1","skill_load":1,"span_seconds":300,"tool_error":0}],"skills":{}}
```

The rates are `n/a` in text and `null` in JSON for a session with fewer
than two events. `review` events are excluded from the countable-kind
tallies, but still count toward session `event_count`, `span_seconds`,
and the `gate_denial_rate` denominator.

When the deduped events include Round-1 reviews (`kind` `"review"` with
`review_round` equal to `1` and boolean `review_passed`), `summarize`
also computes rolling Round-1 review accept rates and calibration-drift
alerts:

- `--window N`: rolling window size over the most recent `N` Round-1
  review events in each group, after sorting stably by timestamp `ts`
  (default `20`, must be integer `>= 1`; invalid values exit 2).
- `--floor RATE`: minimum acceptable accept rate (default `0.25`, must be
  a finite number between `0.0` and `1.0` inclusive; invalid values exit
  2).
- Grouping: each Round-1 review event is placed into `by_model_tier` if
  its `model_tier` is non-empty and into `by_skill` if its `skill` is
  non-empty (an event with both goes into both). When both `model_tier`
  and `skill` are absent or empty, the event falls back to
  `by_model_tier` under `unknown`.
- Window stats and alerts: each group reports `total_count`,
  `window_count` (up to `window`), `passed_count`, `accept_rate`
  (`passed_count / window_count`, rounded to 4 decimal places),
  `cold_start` (`true` when `window_count < window`), and `alert`.
  Cold-start groups suppress alerts (`alert` is `false` when
  `cold_start` is `true`). Once `window_count == window`, `alert` is
  `true` when the unrounded `raw_rate` (`passed_count / window_count`)
  is strictly less than `floor`.
- Omission when absent: if zero Round-1 review events exist, `reviews`
  is omitted from both text and JSON output.

When Round-1 review events are present, JSON output adds a top-level
`reviews` object with `window`, `floor`, `by_model_tier`, `by_skill`,
and `calibration_alerts` (each alert entry has `dimension`, `name`,
`window_count`, `passed_count`, `accept_rate`, and `floor`). Text
output appends:

```
reviews: window=<N> floor=<RATE>
review <dimension> <name> total=<total_count> window_count=<window_count> passed=<passed_count> accept_rate=<accept_rate> cold_start=<true|false> alert=<true|false>
calibration_alerts: <count>
calibration_alert <dimension>=<name> accept_rate=<accept_rate> floor=<floor> window_count=<window_count> passed=<passed_count>
```

`summarize` always exits 0 when its inputs and options are valid,
including when calibration alerts fire.

## sprawl

```
friction-telemetry sprawl [--repo DIR] [--allowed PATH]...
    [--stray-limit N] [--json]
```

Checks a git working tree for modified, staged, or untracked files
outside allowed paths. It runs read-only `git status --porcelain -uall -z`
so untracked subdirectories are expanded to individual files and counted
per file. Rename (`R`) and copy (`C`) records consume the extra
original-path entry from `-z` output and check the destination path.
`sprawl` never modifies the repository.

- `--repo DIR`: repository or subdirectory to inspect (default `.`).
  When `--repo` points to a subdirectory inside the git repository, git
  status is scoped to that subdirectory (`-- .`), while reported paths
  remain relative to the git top-level directory.
- `--allowed PATH`: repeatable allowed file or directory path. Relative
  `--allowed` paths are normalized lexically relative to `--repo`
  (symlink components in a relative `--allowed` path are not
  dereferenced), while absolute `--allowed` paths resolve by real path;
  in both cases, the normalized path must stay inside the git top-level
  directory. Matching uses segment boundaries: `--allowed src` matches
  `src` and `src/file.py`, not `src_extra/file.py` (`.` allows the
  inspected `--repo` directory -- the whole repository when `--repo` is
  the git top-level, or that subdirectory when `--repo` points inside
  one).
- `--stray-limit N`: non-negative integer threshold before an alert
  fires (default `5`). An alert fires when `stray_count > stray_limit`.
- `--json`: emit a single canonical JSON object instead of text.

Invalid options or inputs exit 2 with a diagnostic on stderr: a missing
or non-directory `--repo`, a `--repo` outside a git repository, a
negative or non-integer `--stray-limit`, or an `--allowed` path that is
empty, whitespace-only, or escapes the git top-level directory. When
inputs and options are valid, `sprawl` exits 0 even when a sprawl alert
fires.

Text output prints:

```
sprawl stray_count=<count> stray_limit=<limit> alert=<true|false>
stray_file <path>
sprawl_alert stray_count=<count> exceeds stray_limit=<limit>
```

One `stray_file` line is printed for each sorted stray path, and
`sprawl_alert` is printed only when `alert` is `true`. JSON output
contains `repo` (resolved git top-level path), `stray_limit`,
`stray_count`, `alert`, `allowed_paths` (sorted, deduplicated, normalized
paths relative to git top-level), and `stray_files` (sorted stray paths
relative to git top-level).

## Input rules

- Input diagnostics for events and claims name the file and the 1-based
  physical line number, for example
  `friction-telemetry: error: bad.jsonl:1: schema_version: bad value None`.
  Blank lines count toward the number.
- `verify` and `summarize` stop at the first invalid line (exit 2).
  Strict JSON Lines parsing in both commands also rejects non-standard
  `NaN`, `Infinity`, and `-Infinity` literals anywhere in a record as
  `malformed JSON` with the file name and 1-based physical line number
  (exit 2). `ingest` skips a bad line with a warning and goes on.
- A missing `--out` file is created by `ingest` and `claim`.
- A directory is rejected, not skipped: `ingest` on a directory exits 2
  with `cannot read file`, and `ingest --out` or `claim --out` on a
  directory exits 2 with `cannot write file`. Other paths, such as a
  pipe or `/dev/null`, are read normally, and `ingest --out` writes to
  them normally. `claim --out` needs a seekable file: on a pipe it
  exits 2 with `cannot write file`, while `/dev/null` works.
- `ingest` exits 2 and writes nothing when `--out` names the same file
  as `--input` (a symlink or a hard link to it counts).
- A symlink is followed for every input and output path.

## Source coverage and its limits

`ingest` maps only what each source records today.

Claude Code (`--source claude`). The input is the converter output of
the session events tool (`tools/session_events/`), not a raw transcript.
It maps these events and no others:

| Converter `event` | Event kind | `detail` |
|-------------------|------------|----------|
| `skill.invoked` | `skill_load` | `skill loaded: <skill>` |
| `session.compacted` | `compaction` | `context compacted`, or `context compacted: <trigger>` |
| `tool.error` | `tool_error` | `tool error`, or `tool error: <tool>` |
| `quota.exhausted` | `quota_exhausted` | `usage limit reached`, or `usage limit reached: status <status>` |
| `session.resumed` | `restart` | `session resumed` |

The claude source cannot supply gate decisions (`gate_denied`,
`gate_allowed`) or session start and end, so it never writes those
kinds. `--session-id` is required for this source, because the converter
output carries no session id; every event gets that id.

The converter records a usage limit only for an API error of type
`rate_limit`. Other API errors, and ordinary text that mentions 429,
give no `quota.exhausted` event, so `ingest` writes no
`quota_exhausted` for them. A 429 or RESOURCE_EXHAUSTED mention in text
is deliberately not a signal, because an ordinary message that discusses
429 must not count. A `session.resumed` event appears only in sessions
where a SessionStart hook ran, as `tools/session_events/README.md` says.

Skipped without a warning: `user.message`, `assistant.message`,
`subagent.started` and `subagent.completed`. `assistant.message` is
skipped even when it is the text of a usage-limit error, because the
`quota.exhausted` event that follows it is the signal and the text would
count one limit twice. Any other event name gives a warning.

Example: a small transcript with a compaction, a failed tool call, a
rate-limit error and a resume, run through the converter and then
`ingest`:

```
$ python3 tools/session_events/session_to_events.py t.jsonl --out conv.jsonl
$ cat conv.jsonl
{"ts": "2026-03-01T10:00:00Z", "event": "session.compacted", "trigger": "auto"}
{"ts": "2026-03-01T10:01:05Z", "event": "tool.error", "tool_use_id": "toolu_1", "tool": "Bash"}
{"ts": "2026-03-01T10:02:00Z", "event": "assistant.message", "model": "<synthetic>", "text": "Usage limit reached"}
{"ts": "2026-03-01T10:02:00Z", "event": "quota.exhausted", "status": 429}
{"ts": "2026-03-01T10:03:00Z", "event": "session.resumed"}
$ friction-telemetry.sh ingest --source claude --input conv.jsonl --session-id s1
{"detail":"context compacted: auto","event_id":"19a3ace7960ed265","harness":"claude","kind":"compaction","schema_version":"1","session_id":"s1","source":"session-events","ts":"2026-03-01T10:00:00Z"}
{"detail":"tool error: Bash","event_id":"1e308662d02d360d","harness":"claude","kind":"tool_error","schema_version":"1","session_id":"s1","source":"session-events","ts":"2026-03-01T10:01:05Z"}
{"detail":"usage limit reached: status 429","event_id":"a832eac58e157611","harness":"claude","kind":"quota_exhausted","schema_version":"1","session_id":"s1","source":"session-events","ts":"2026-03-01T10:02:00Z"}
{"detail":"session resumed","event_id":"ef8c041e111c67d6","harness":"claude","kind":"restart","schema_version":"1","session_id":"s1","source":"session-events","ts":"2026-03-01T10:03:00Z"}
```

OpenCode (`--source opencode`). It maps these records and no others:

| OpenCode `event` | Event kind |
|------------------|------------|
| `session_start` with `source` `compact` | `compaction` |
| `session_start` with any other `source` | `session_start` |
| `tool_denied` | `gate_denied` |
| `tool_error` | `tool_error` |
| `tool_after_skill` | `skill_load` |
| `prompt` with `gateCount` 0 | `gate_allowed` |
| `session_deleted` | `session_end` |

A `prompt` with any other `gateCount` is skipped without a warning.
`ingest` does not write `quota_exhausted` or `restart` for this source. Skipped
without a warning: `compaction_deduped`, `compaction_skipped_subagent`,
`prompt_skipped_subagent`, `tool_after_skipped_subagent`, `setup`,
`idle`, `shutdown`, `compaction`, `provider_retry` and `usage_limit`.
Any other event name gives a warning. A mapped
record with no string `sessionID` or with an invalid `ts` is skipped with
a warning.

Antigravity (`--source agy`). Each line is already an event, so it passes
through the schema check and is written in canonical form. A line that
fails the check, or whose `harness` is not `agy`, is skipped with a
warning.

## Opt-in emitter

`hooks/agy/dispatch.py` can append events to a log file when the
environment variable `STS_TELEMETRY_LOG` names a file. It is off by
default and fails open: it never prints, never raises and never changes
what the hook returns. The kinds it logs and its rules are in the
section "Friction telemetry in hooks/agy/dispatch.py" of
`hooks/README.md`. That emitter skips the write when the path is not a
regular file (a directory or a named pipe). The commands above reject
a directory, and `claim --out` also exits 2 on a pipe because it needs
a seekable file.

## Tests

```
tools/friction_telemetry/tests/run.sh
python3 -B -m unittest discover -s tools/friction_telemetry/tests -p 'test_*.py'
```

`run.sh` passes extra arguments to unittest. The tests are hermetic:
they work in temporary directories that they remove afterward. The
tests that need `shellcheck` skip themselves without it; the other
wrapper tests run. CI (`.github/workflows/validate.yml`) runs the suite on
Python 3.12, 3.13 and 3.14 and runs `shellcheck` on both scripts
(`friction-telemetry.sh`, `tests/run.sh`).
