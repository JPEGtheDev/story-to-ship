---
title: "Eval Runner Redaction"
description: "What the eval runner hides before it writes or prints, how it recognizes a secret, and what it does not catch."
domain: testing
subdomain: evals
tags: [testing, evals, redaction, secrets]
related:
  - "INDEX.md"
---

# Eval Runner Redaction

The eval runner in `tools/eval_runner` redacts secrets before it writes or
prints. The rules are in `tools/eval_runner/redact.py`. Every hidden value or
match becomes the fixed text `[REDACTED]`.

Graders and judges read the unchanged output of the run. Redaction applies to
what the runner writes and prints.

## Where redaction happens

| Output | Rule applied |
|--------|--------------|
| Saved run, `checkpoint.jsonl` (start records and finished records) | Structured data |
| `checkpoint.meta.json` | Structured data, on the saved configuration (`fingerprint`) |
| `aggregate-report.json` | Structured data |
| Exported run JSON | Structured data |
| `manifest.json` | Structured data |
| `export` and `verify` CLI output, errors and notices | Free text with ASCII replacement |
| Printed table | Free text |
| Runner error lines, notices and argument parser output | Free text |
| `eval_audit` output | Free text |
| `grader_selftest` output | Free text |
| `trace_extractor` output (Markdown transcripts, summaries, and errors) | Free text, plus host home directory paths |
| `trace_extractor` argument parser output | Free text |
| `skill_transfer` output (summaries, errors, argument parser output, and JSON report) | Free text on streams and errors; free text on every JSON string and key |
| Uncaught tracebacks, chained exceptions included | Free text |
| Error for a process supervisor that ends without a result | Free text |

Manifest sealing refuses artifact filenames that contain secrets instead of
redacting inside `manifest.json`.

The traceback hook is installed when the runner, `export`, `eval_audit`,
`grader_selftest`, `trace_extractor` or `skill_transfer` runs as a program. If
the hook cannot redact a traceback, it prints a fixed line and withholds the
traceback.

The free-text rule replaces environment secrets and key formats. The
structured data rule hides values by field name. It also applies the free-text
rule to the strings it keeps.

### Trace extraction and transfer verification

`trace_extractor` writes pure-ASCII Markdown from raw OpenCode JSON Lines (JSONL)
streams or canonical traces. After applying the free-text rule, it replaces
configured or process host home directory paths (including JSON-escaped slash
forms) and generic `/home/<user>` or `/Users/<user>` prefixes with `[REDACTED]`.
When a trace carries a provider Hypertext Transfer Protocol (HTTP) error event
or `http_error` record, `trace_extractor` withholds non-blank message, trace
text, tool outputs, and tool inputs, keeping only the sanitized error status,
type, and message.

`skill_transfer` writes trial Markdown transcripts through `trace_extractor`,
applies the free-text rule to every string and dictionary key in its
`--output-json` report, passes command-line interface summaries and error lines
through the free-text redaction rule (`redact_text`) before pure-ASCII
conversion, and wraps argument-parser output in `RedactingStream`.

## Structured data

A value is kept only when its field name is on the allowlist. Names are
compared without regard to case. A list takes the name of the field that holds
it. Data nested under a name that is not on the list is hidden whole. The keys
stay. A kept value must be a string, number, boolean or null. Any other type is
hidden. A structure that contains itself is cut with `[REDACTED]`.

Dictionary keys get only the free-text rule.

### Allowlisted names

Saved run:

`run_key`, `trace`, `grader_results`, `score`, `passed`, `unscored`,
`timestamp`, `schema_version`, `case_id`, `harness`, `arm`, `run_index`,
`judge`, `status`, `exit_status`, `tool_invocations`, `tool`, `input`,
`assistant_final_message`, `full_trace_text`, `rate_limited`, `timed_out`,
`workspace_snapshot`, `duration_seconds`, `name`, `grader_type`, `skipped`,
`details`, `votes`, `http_error`, `status_code`, `error_type`, `message`

Tool inputs the adapters write:

`command`, `file_path`, `old_string`, `new_string`, `content`, `description`,
`prompt`, `subagent_type`, `model`, `skill`, `args`

A tool input under a name that is not on the allowlist is hidden. This includes
any file text that it holds.

Run settings file:

`fingerprint`, `max_runs`, `global`, `harnesses`, `cases`, `timeout`,
`judge_model`, `judge_url`, `env_model`, `reasoning_effort`, `max_thinking_tokens`,
`max_output_tokens`, `subagent_model`, `opus_alias`, `sonnet_alias`,
`haiku_alias`, `settings_model`, `settings_effort`, `settings_thinking`,
`settings_env`, `opencode_config`, `case`, `grader`

Run settings names with the `judge_` prefix:

`judge_env_model`, `judge_reasoning_effort`, `judge_max_thinking_tokens`,
`judge_max_output_tokens`, `judge_subagent_model`, `judge_opus_alias`,
`judge_sonnet_alias`, `judge_haiku_alias`, `judge_settings_model`,
`judge_settings_effort`, `judge_settings_thinking`, `judge_settings_env`

Keys of `settings_env`:

`ANTHROPIC_MODEL`, `CLAUDE_CODE_EFFORT_LEVEL`, `MAX_THINKING_TOKENS`,
`CLAUDE_CODE_MAX_OUTPUT_TOKENS`, `CLAUDE_CODE_SUBAGENT_MODEL`,
`ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`,
`ANTHROPIC_DEFAULT_HAIKU_MODEL`

Report:

`summary`, `threshold`, `meets_threshold`, `total_runs`, `scored_runs`,
`unscored_runs`, `errored_runs`, `timed_out_runs`, `passed_runs`, `pass_rate`,
`mean_score`, `skipped_graders`, `skipped_grader_count`,
`skipped_grader_counts`, `skipped_cases`, `outcomes`, `by_harness`, `arms`,
`ablation_delta`, `runs`, `runs_not_executed`, `run`, `reason`,
`agent_failures`, `infrastructure_blocks`, `harness_format_mismatches`,
`passes`, `full`, `partial`, `with`, `without`, `claude`, `agy`, `opencode`

Grader type names and the shell tool-call name:

`regex`, `tool_used`, `tool_order`, `llm`, `bash_command`

Example id:

`eval-id`

This is an example id that stays readable.

Snapshot file map:

`files`

Export and manifest:

`scored`, `algorithm`, `entries`, `file`, `sha256`, `manifest_sha256`

### Keys that are ids

Some keys are ids, not field names. An id key does not have to be on the list
for the data nested under it to be kept. A plain value stored directly under an
id is kept only if the id is on the list.

| Name | Keys under it that are ids |
|------|----------------------------|
| `cases` | Two levels: case ids, then the next keys (harness names in the report) |
| `by_harness` | One level: harness names |
| `harnesses` | One level: harness names |
| `arms` | One level: arm names |

### Skipped grader counts

`skipped_grader_counts` maps grader names to counts. Its integer counts are
kept under any grader name.

### File contents

Every value under a map named `files` is hidden. A case named `files` is not
treated as such a map. A workspace snapshot holds file contents in such a map,
so the snapshot's file contents are hidden. File contents repeated in kept tool
inputs, trace text, the final message or grader details are saved, with only the
free-text rule applied. This does not apply to the record of a provider error,
which blanks them.

## Environment secrets

A secret is the value of a variable that meets both conditions:

- The name ends in `KEY`, `TOKEN`, `SECRET` or `PASSWORD`, in any case.
- The value has 8 characters or more.

The runner reads its own process environment at the time of redaction.

The runner matches these spellings of each value:

- the raw value
- what Python's JSON writer, `json.dumps`, writes for it, with non-ASCII
  characters escaped or not, and with the hex digits of `\u` escapes in lower
  or upper case
- what Python's `repr` and `ascii` write for it, each with and without an
  escaped single quote
- each of these JSON, `repr` and `ascii` spellings with `/` written as `\/`
- each spelling above, written by Python's JSON writer, `repr` or `ascii` once
  more. The `/` rewrite is not applied a second time

The last item covers text nested one level deeper, such as a JSON answer that
Python wrote, inside an error message.

When a value begins or ends with white space, the value without it is matched
as well, in the same spellings, if what is left still has 8 characters or more.

Secrets that overlap in the text become one `[REDACTED]`.

## Key formats

A key matches when no letter, digit or underscore comes right before it. It
also matches right after a written-out `\n`, `\r` or `\t`.

| Pattern | Shape |
|---------|-------|
| `sk-[A-Za-z0-9_-]{20,}` | `sk-`, then 20 or more letters, digits, `_` or `-`. Keys that begin `sk-ant-`, `sk-proj-` or `sk-svcacct-` match it |
| `AIza[A-Za-z0-9_-]{35}` | `AIza`, then 35 letters, digits, `_` or `-` |
| `gh[pousr]_[A-Za-z0-9]{36,}` | `ghp_`, `gho_`, `ghu_`, `ghs_` or `ghr_`, then 36 or more letters or digits |
| `github_pat_[A-Za-z0-9_]{22,}` | `github_pat_`, then 22 or more letters, digits or `_` |
| `AKIA[0-9A-Z]{16}(?![0-9A-Z])` | `AKIA`, then 16 digits or capital letters, with no further digit or capital letter after them |

## Provider HTTP errors

The runner looks for a provider error only in a failed run: a nonzero exit
status, a timeout, or a result event marked as an error. It needs a structured
integer status of 400 or more, in one of these places:

- `api_error_status`, on an event with `is_error` or `is_api_error_message`
  set to true
- on an error event: `error.status_code`, `error.statusCode`, `error.status`
  or `error.data.statusCode`

The first event with such a status is the one recorded. This holds even if the
run recovered from that error and failed later for another reason. A rate limit,
such as status 429, stops the evaluation instead, and no finished record is saved
for that run.

An error event has `"type": "error"` or `"event": "error"`. The second is the
`agy` shape.

The saved `http_error` holds only `status_code`, `error_type` and `message`.
Both texts get the free-text rule. Each is then cut before the first `{`, `<`,
or `[` that does not begin `[REDACTED]`. It is then trimmed and limited to 300
characters. When the limit would cut through a `[REDACTED]` marker, the marker
and any space before it are dropped.

A Claude API error result can record `success` as its `error_type`.

In the saved record of such a run:

- the workspace snapshot is dropped
- a non-blank final message and a non-blank full trace text become
  `[REDACTED]`
- tool inputs are emptied; tool names stay
- non-empty grader details become `[REDACTED]`

For the `claude` and `agy` judges, the runner looks for the text
`API Error: <status>` with a status of 400 or more, anywhere in the judge output.
A judge run that exits with a nonzero status, or gives no clear verdict, is then
recorded as a provider error. This holds also when the judge only quotes the text
from its subject. The recorded error says `provider error <status>` and omits the
judge output. A rate limit, such as status 429, stops the evaluation instead, and
no finished record is saved for that run.

The `local` judge does not look for this text or for a rate limit. For a vote, an
HTTP status other than 200, also 429, gives a failed vote whose recorded error
names the status and omits the response body, and the evaluation goes on. A
response that is not valid chat completion JSON also gives an error without the
body, but a reply with no clear verdict is recorded with the reply text. At
startup, a status other than 200 from `/v1/models` stops the runner before any
run.

## What is not caught

- Any secret that is neither such an environment value nor a listed key format.
  This holds even when the words around it say that it is a password.
- A key in a listed format stays when a letter, digit or underscore is right
  before it: after a terminal color code (ends in `m`), a written-out `\u0022`
  or `_`, not a written-out `\n`, `\r`, `\t`. An environment secret is still hidden.
- An environment value shorter than 8 characters, or under a name with another
  ending.
- Encoded secrets, such as base64 or URL encoding.
- The repr of bytes of a value that holds a non-ASCII character. Python writes
  its UTF-8 bytes as `\x` escapes.
- A value with `&` or `<` that another JSON writer writes as `\u0026` or
  `\u003c`. Only the spellings of Python's JSON writer are matched.
- Text nested deeper than the two levels above, when the deeper level changes
  how the value is written.
- Other ways of writing a value that change it, such as shell quoting or HTML
  escapes.
- A secret split across two writes, or cut apart before the write.
- A secret of several lines whose lines stand in the text one by one.
- File contents copied into a kept tool input, the trace text, the final
  message or grader details, unless the free-text rule matches. This does not
  apply to the record of a provider error, which blanks them.
- A secret in a dictionary key that the free-text rule does not match. Keys get
  no other rule.
- Text elsewhere in a saved run that repeats a hidden tool input. A tool input
  hidden under `tool_invocations` stays readable inside `full_trace_text`
  unless the free-text rule matches it.
- A provider error in a run that then succeeds. The record of such a run is not
  blanked.
- A provider error without a structured status, whatever the harness. The
  record of such a run is not blanked. The `agy` error event shape was not
  checked against a real `agy` binary.
- A judge provider error without the text `API Error: <status>`. The recorded
  error can then hold the judge output.
- A plain-text provider message. Up to 300 characters of it are saved.
- An OpenCode error that names its status differently. The status field names
  are taken from common shapes and were not checked against a real OpenCode
  error.
- Lines saved in `checkpoint.jsonl` before redaction was added. They are not
  rewritten.
- Workspaces kept with `--keep-temp`. They are not redacted.

## Resume

A case id that contains an environment secret value or a listed key format is
saved redacted. Resume then does not find that run and repeats it.

A resume redacts the current configuration before it compares it with the saved
one. A saved configuration that holds a raw secret may therefore be refused.

A saved `checkpoint.meta.json` that already holds a raw secret keeps it until a
resume rewrites the file or `--no-resume` replaces it. A resume redacts the
merged configuration before it rewrites the file. A refused resume leaves the
file as it was.
