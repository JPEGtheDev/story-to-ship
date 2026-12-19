# session-events converter

Reads a Claude Code session transcript (a JSON Lines file, one JSON object
per line) and writes an events JSON Lines file: one JSON object per event,
in transcript order. It exists so an agent template that audits a real
session has a compact, structured record of what happened in that session
instead of the raw transcript.

## Usage

```
python3 session_to_events.py TRANSCRIPT [--out PATH] [--max-text N]
```

- `TRANSCRIPT`: path to the transcript JSON Lines file (read as UTF-8).
- `--out PATH`: write events to this path. Without it, events go to stdout.
- `--max-text N`: maximum characters kept per text field. Defaults to 2000.

Each output line is one JSON object, written with the standard library
`json` module's default (ASCII-safe) encoding, so the output file is plain
ASCII even when the transcript contains non-ASCII text.

## Event schema

| event | fields |
|---|---|
| `user.message` | `ts`, `event`, `text` |
| `assistant.message` | `ts`, `event`, `model`, `text` |
| `skill.invoked` | `ts`, `event`, `skill` |
| `subagent.started` | `ts`, `event`, `tool_use_id`, `agent_type`, `model` |
| `subagent.completed` | `ts`, `event`, `tool_use_id`, `text` |
| `session.compacted` | `ts`, `event`, `trigger` |
| `tool.error` | `ts`, `event`, `tool_use_id`, `tool` |
| `quota.exhausted` | `ts`, `event`, `status` |
| `session.resumed` | `ts`, `event` |

`ts` is the source record's top-level `timestamp`, or `null` when the
record has none.

- `trigger` is the boundary's `compactMetadata.trigger`, or `null` when
  absent.
- `tool` is the tool name as the transcript gives it, or `null` when no
  earlier tool call has that id. `tool_use_id` is `null` when the result
  carries none.
- `status` is the record's `apiErrorStatus`, or `null`.

## Conversion conventions

- A tool-result block in a user record is considered for
  `subagent.completed` only when its tool_use_id matches an Agent tool_use
  already seen earlier in the conversion. A tool-result block
  with is_error true also yields a `tool.error` (rule below).
- A tool-result block that acknowledges an asynchronous agent launch (its
  flattened text starts with "Async agent launched successfully") is
  skipped: it is not the agent's real result, just a launch acknowledgment.
- A task-notification user message (its content starts with
  `<task-notification>`) is converted to a `subagent.completed` event; this
  is where the real result of a backgrounded agent arrives.
- Thinking blocks are skipped. In a user record whose content is a list,
  only tool-result blocks are converted; every other block is skipped,
  including a real prompt sent as a text block in that list, so such a
  prompt yields no `user.message`.
- A `<synthetic>` model string is kept verbatim rather than being treated
  as missing or normalized away.
- Text fields are truncated to a maximum length (2000 characters by
  default) so a single long message cannot dominate the output.
- A compact summary (a user record with `isCompactSummary` true, whatever
  its content) produces no event, so it does not show as a
  `user.message`. Each system record with subtype `compact_boundary` yields
  one `session.compacted`, even when no summary follows.
- `tool.error`: only a tool_result block whose is_error is the JSON value
  true counts. A denial is not a tool error: a record with a top-level
  `toolDenialKind` (not null), or a top-level `permissionDecision` whose
  decision is reject, gives no `tool.error`. When a record has neither
  marker, a result whose text starts at its first character with one of
  these forms is also treated as a denial: "PreToolUse:" followed by a
  tool name and " hook error:", "Permission for this action was denied",
  "Permission for this command was denied", "The user doesn't want to
  proceed with this tool use", "[Tool call interrupted:". Matching is
  case-sensitive and anchored at the start, so a failed command whose
  output merely mentions a hook error later in its text still gives a
  `tool.error`. A failed Agent call gives a `tool.error` and keeps its
  `subagent.completed` event.
- `quota.exhausted`: an assistant record with `isApiErrorMessage` true and
  error `rate_limit`. Other API errors (for example server_error or
  authentication_failed) and ordinary text that mentions error 429 give
  none. The record still yields its `assistant.message` event first.
- `session.resumed`: one per `SessionStart:resume` hook attachment. Resume
  attachments that directly follow each other (no other record between)
  count once, using the first one's timestamp. A `SessionStart:compact`
  attachment yields nothing and breaks adjacency. Resumes show only in
  sessions where a SessionStart hook ran.
- The new events carry no tool input and no error or message text: only
  the fields in the table.
- Subagent (sidechain) records are converted like the others.

## Scope

Compaction and session resume are recorded (`session.compacted`,
`session.resumed`), along with tool errors and usage limits. This schema is
still a subset of the events the postmortem-reviewer agent template can
reference, not that template's full event list: some kinds, such as
tool-execution-start events, are out of scope for this converter.

### Limits of each source

- Claude Code transcripts (this converter): records compactions, tool
  errors, usage limits (`rate_limit` only) and resumes (only when a
  SessionStart hook ran). The denial fallback by text matches only the
  forms listed above; a denial worded differently and carrying no marker
  would count as a tool error. A call the host skipped because a message
  arrived first (its result text begins with "<tool_use_error>This call has
  not run, because a message for you came first") did not fail, but it is
  recorded as a `tool.error`, so tool errors from this source can include
  skipped calls.
- OpenCode plugin debug log (`opencode/plugin.ts`, written only when the
  debug log is on, as a JSON line per entry; turn it on with the
  environment variable `STS_OPENCODE_DEBUG=1` or the plugin option
  `debugLogPath`): records a compaction of a main session as a
  `session_start` line with source compact, when the plugin receives a
  compaction signal. The plugin handles the events `session.compacted`,
  `session.compaction.completed` and `session.compaction.succeeded`, and
  registers the session hook `compacted`. A search of the installed
  OpenCode host 2.5.1 binary found none of those three event names (0
  matches each); that host names its event `session.compaction.ended`,
  which the plugin does not handle, and its own hook calls were not seen
  to use `compacted`. So on host 2.5.1 no compaction line is expected, and
  zero lines there does not mean zero compactions (a static read of the
  binary, not a live run). A compaction of a subagent session logs only
  `compaction_skipped_subagent`. A second compaction signal for the same
  session inside the dedup window (2000 ms by default, option
  `compactionDedupMs`) logs only `compaction_deduped`; it may be the same
  compaction reported twice, so do not add those lines to a compaction
  count. A failed tool is a
  `tool_error` line with fields `sessionID` and `tool` (also for subagent
  sessions), written when a tool call ends with status error. A call denied
  by this plugin's hooks is logged as `tool_denied` only; a call blocked by
  OpenCode's own permission rules also ends with status error, so it is
  logged as `tool_error`, and those host denials count as tool errors.
  The debug log cannot record a usage limit or a session resume: the host
  events the plugin receives were checked in the installed OpenCode host
  2.5.1 by reading its code, and no resume event exists there; the retry
  and error events seen there have an unverified payload shape, so neither
  is logged. The `tool_denied` and host permission denial behavior was
  read from host 2.5.1 and not observed in a live run.
- The OpenCode log is a separate file from the events file this converter
  writes, and this converter does not read it.

## Continuous integration

The unit tests for this tool run automatically in CI.
