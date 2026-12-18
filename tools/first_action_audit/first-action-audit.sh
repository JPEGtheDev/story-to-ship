#!/usr/bin/env bash
# first-action-audit.sh -- audits a Claude Code or Antigravity session transcript
# JSONL for bootstrap-first compliance after every context compaction.
#
# Built after a 2026-08-09 incident where a preserved-segment replay
# (pre-compaction tool calls carried into a continuation context) was
# misread as a first-action miss: this script excludes any candidate
# message whose timestamp is not strictly AFTER the compact_boundary that
# opens its window, even if that message appears later in file order.
# Verified CLI transcript schema version: 2.1.220.
# Each compact_boundary opens a window that runs to the next boundary; the
# script prints one BOUNDARY/listing/VERDICT block per window, in file
# order, and exits 1 if any window is a MISS.
#
# Antigravity transcript.jsonl files (CHECKPOINT and PLANNER_RESPONSE lines keyed
# by step_index) are detected automatically, with no flag. A file holding any
# Claude Code compact_boundary line or non-sidechain assistant tool_use line is
# audited as Claude Code; otherwise a file with a valid Antigravity boundary or
# candidate is audited as Antigravity; any other file prints the empty-transcript
# result (BOUNDARY=none, VERDICT=NO_TOOL_CALLS).
#
# Fail LOUD by design: this is an audit tool, the deliberate inverse of this
# repo's fail-open hooks (see hooks/bootstrap-gate-pre.sh). Usage and
# environment problems (missing argument, unreadable/nonexistent file,
# missing jq) exit 2. Content problems (malformed lines, a real miss) are
# reported on stdout/stderr with exit 0 or 1, except that a file audited by the
# Claude-path parse program (one the Antigravity path does not claim) exits 2
# when a bare JSON line is any non-object value except null (for example `123`,
# `[1]`, `"x"`, `true` or `false`) or a main-thread assistant message's content is
# a string: the jq program fails (existing behavior). A bare `null` line is
# skipped and exits 0.
#
# Usage: first-action-audit.sh TRANSCRIPT_JSONL [N]
#   TRANSCRIPT_JSONL = a Claude Code or Antigravity transcript.jsonl (auto-detected).
#   N = max first-calls listing lines, default 3.

usage() {
  echo "Usage: $(basename "$0") TRANSCRIPT_JSONL [N]" >&2
}

if [[ $# -lt 1 ]]; then
  usage
  exit 2
fi

TRANSCRIPT="$1"
N="${2:-3}"

# Argument-syntax errors precede environment checks: validate N before
# touching jq or the filesystem, so a bad N never leaks internal detail.
if [[ ! "$N" =~ ^[0-9]+$ ]]; then
  usage
  exit 2
fi

if ! command -v jq &>/dev/null; then
  echo "$(basename "$0"): jq is required but not found in PATH" >&2
  exit 2
fi

# Require a readable REGULAR file: -r alone also passes for directories
# (readable/searchable), which would otherwise fall through jq into a
# fabricated NO_TOOL_CALLS verdict.
if [[ ! -f "$TRANSCRIPT" || ! -r "$TRANSCRIPT" ]]; then
  echo "$(basename "$0"): cannot read transcript file (not a readable regular file): $TRANSCRIPT" >&2
  exit 2
fi

# An audit tool must never fall through a failed jq call into a fabricated
# verdict: every jq invocation's exit status is checked via check_rc.
check_rc() {
  local rc="$1"
  if [[ "$rc" -ne 0 ]]; then
    echo "$(basename "$0"): internal jq failure (exit $rc) -- aborting" >&2
    exit 2
  fi
}

# Pass 1: parse each line as JSON, skipping (and counting) lines that fail
# to parse. It also drops candidate assistant messages missing a string
# .timestamp into the same bad count. It collects every
# system/compact_boundary .timestamp in file order (boundaries are assumed
# to increase in file order; a boundary without a string timestamp is
# skipped). Candidates are main-thread assistant messages containing at
# least one tool_use item. Each candidate is assigned to the window of the
# last boundary whose timestamp is strictly less than the candidate's;
# candidates not strictly after the first boundary belong to no window.
# With no boundary there is one window, tagged "none", holding every
# candidate.
# jq program: $-identifiers are jq variables, not shell expansions
# shellcheck disable=SC2016
readonly PARSE_PROG='
(reduce inputs as $line (
  {parsed: [], bad: 0};
  ($line | try fromjson catch {"__malformed": true}) as $v
  | if ($v|type)=="object" and ($v.__malformed // false) then
      .bad += 1
    else
      .parsed += [$v]
    end
)) as $p1
| ($p1.parsed) as $all
| ( [ $all[] | select(.type=="system" and .subtype=="compact_boundary") | .timestamp
      | select(type=="string") ] ) as $boundaries
| (reduce $all[] as $line (
    {cands: [], bad: $p1.bad};
    if ($line.type=="assistant") and ($line.isSidechain != true)
       and (($line.message.content // []) | any(.type=="tool_use")) then
      if ($line.timestamp|type) != "string" then
        .bad += 1
      else
        .cands += [{
          ts: $line.timestamp,
          tools: [ $line.message.content[] | select(.type=="tool_use")
                   | {name: .name, skill: (.input.skill // "")} ]
        }]
      end
    else
      .
    end
  )) as $r
| ($r.cands) as $all_cands
| ($boundaries|length) as $nb
| (
    if $nb == 0 then
      [ {boundary: "none", candidates: $all_cands} ]
    else
      ( $all_cands | map(
          . as $c
          | ( [ range(0; $nb) as $i
                | select($boundaries[$i] < $c.ts) | $i ] ) as $idxs
          | $c + {widx: $idxs[-1]}
        ) ) as $cands_with_widx
      | [ range(0; $nb) as $i
          | { boundary: $boundaries[$i],
              candidates: [ $cands_with_widx[] | select(.widx == $i) | {ts, tools} ] } ]
    end
  ) as $windows
| {bad: $r.bad, windows: $windows}
'

# Antigravity path (no new flag), checked before PARSE_PROG so that its
# non-object guards protect this path. It re-reads the lines with pass 1's
# parse rules and is used only when no Claude line exists and the file holds at
# least one valid CHECKPOINT boundary or one valid candidate (a DONE MODEL
# PLANNER_RESPONSE step with a non-empty tool_calls array). Its bad count is the
# malformed-line count: the number of lines that fail JSON parsing; a valid
# object with a __malformed key is not counted. The Claude path's parse program
# (PARSE_PROG, not this one) also counts any valid object whose __malformed value
# is truthy (true, 1 or a string; false and null are not), and any candidate
# assistant message without a string .timestamp.
# Windows: valid boundaries and valid candidates are each sorted by integer
# step_index (jq sort_by is stable, so equal steps keep file order). One window
# per boundary, in that order, labeled by the boundary's created_at (when a
# non-empty string) or step-<step_index>; a window with no candidates still
# prints. A candidate belongs to the window of the LAST boundary whose
# step_index is strictly less than the candidate's step_index; a candidate at or
# before the first boundary belongs to no window and is listed nowhere. With no
# valid boundary, one window labeled none holds every valid candidate.
# A step_index is an integer when it is a JSON number equal to its floor (5320.0
# is accepted; true, "5320" and 5320.5 are not). Lines that parse as JSON but fail
# the shape rules are ignored silently; only lines that fail to parse are counted
# in the malformed-line warning.
# jq program: $-identifiers are jq variables, not shell expansions
# shellcheck disable=SC2016
readonly AG_PROG='
def is_int: (type=="number") and (. == floor);
def step_ts: if (.created_at|type)=="string" and (.created_at|length)>0 then .created_at else "step-\(.step_index)" end;
def is_done_step(src; typ): (type=="object") and (.step_index|is_int) and .source==src and .type==typ and .status=="DONE";
def is_boundary: is_done_step("SYSTEM"; "CHECKPOINT");
def is_candidate: is_done_step("MODEL"; "PLANNER_RESPONSE") and ((.tool_calls|type)=="array") and ((.tool_calls|length)>0);
def skill_re: "(^|[/\\\\])skills[/\\\\]([A-Za-z0-9._-]+)[/\\\\]SKILL\\.md$";
def read_path: (if (.args|type)=="object" then .args.Path else null end) as $p | if ($p|type)=="string" then $p else "" end;
def unquote_once: if length>=2 and startswith("\"") and endswith("\"") then .[1:-1] else . end;
def call_name: if (.name|type)=="string" then .name else "unknown" end;
def plain_entry: {name: call_name, skill: ""};
def tool_entry:
  if call_name=="read_file" then
    ((read_path | unquote_once) as $p
     | if ($p|test(skill_re)) then {name: "Skill", skill: ($p|match(skill_re).captures[1].string)}
       else plain_entry end)
  else plain_entry end;
def cand_entry: {ts: step_ts, tools: [ .tool_calls[] | select(type=="object") | tool_entry ]};
def window_for($cs; $b; $nx):
  { boundary: ($b|step_ts),
    candidates: [ $cs[] | select(.step_index > $b.step_index
                                 and ($nx == null or .step_index <= $nx))
                  | cand_entry ] };
(reduce inputs as $line (
  {parsed: [], bad: 0};
  ($line | try {ok: fromjson} catch {bad: true}) as $v
  | if ($v|has("ok")) then .parsed += [$v.ok] else .bad += 1 end
)) as $p1
| ($p1.parsed | map(select(type=="object"))) as $objs
| ( any($objs[]; .type=="system" and .subtype=="compact_boundary")
    or any($objs[]; .type=="assistant" and .isSidechain != true
         and ((.message|type)=="object") and ((.message.content|type)=="array")
         and any(.message.content[]?; type=="object" and .type=="tool_use")) ) as $claude
| ( [ $objs[] | select(is_boundary) ] | sort_by(.step_index) ) as $bs
| ( [ $objs[] | select(is_candidate) ] | sort_by(.step_index) ) as $cs
| ((($bs|length) > 0 or ($cs|length) > 0) and ($claude|not)) as $use
| { use: $use,
    bad: $p1.bad,
    windows: ( if ($use|not) then []
      elif ($bs|length) == 0 then
        [ { boundary: "none", candidates: [ $cs[] | cand_entry ] } ]
      else
        [ range(0; $bs|length) as $i
          | window_for($cs; $bs[$i];
                       (if $i + 1 < ($bs|length) then $bs[$i + 1].step_index else null end)) ]
      end ) }
'
AG_RESULT="$(jq -Rn "$AG_PROG" "$TRANSCRIPT")"
check_rc "$?"
AG_USE="$(jq -r '.use' <<<"$AG_RESULT")"
check_rc "$?"
if [[ "$AG_USE" == "true" ]]; then
  RESULT="$(jq -c '{bad, windows}' <<<"$AG_RESULT")"
  check_rc "$?"
else
  RESULT="$(jq -Rn "$PARSE_PROG" "$TRANSCRIPT")"
  check_rc "$?"
fi

# Pass 2: derive the listing lines and the verdict from pass 1's output.
# jq program: $-identifiers are jq variables, not shell expansions
# shellcheck disable=SC2016
readonly REPORT_PROG='
# Plugin skills are listed as "<plugin>:<skill>"; compare the bare name (strip through the last colon).
def bare_skill: if type=="string" then sub("^.*:"; "") else "" end;
. as $in
| (
    reduce $in.windows[] as $w (
      {lines: [], exit: 0};
      ($w.boundary) as $boundary
      | ($w.candidates) as $cands
      | ( [ $cands[] | .ts as $ts | .tools[]
            | (if .name=="Skill" then "\($ts) Skill \(.skill)" else "\($ts) \(.name)" end) ] ) as $listing_all
      | ($listing_all[0:$n]) as $listing
      | (
          if ($cands|length)==0 then
            {verdict_line: "VERDICT=NO_TOOL_CALLS", exit: 0}
          else
            ($cands[0]) as $first
            | ($first.tools) as $tools
            | if ($tools|length)==1 and $tools[0].name=="Skill" and ($tools[0].skill | bare_skill)=="session-bootstrap" then
                {verdict_line: "VERDICT=CLEAN", exit: 0}
              else
                ( [$tools[] | select(.name!="Skill" or (.skill | bare_skill)!="session-bootstrap")] | .[0] ) as $miss
                | {verdict_line: "VERDICT=MISS \($miss.name // "unknown") at \($first.ts)", exit: 1}
              end
          end
        ) as $v
      | {
          lines: (.lines + (["BOUNDARY=\($boundary)"] + $listing + [$v.verdict_line])),
          exit: (if $v.exit == 1 then 1 else .exit end)
        }
    )
  ) as $out
| {lines: $out.lines, exit: $out.exit, bad: $in.bad}
'

REPORT="$(jq -c --argjson n "$N" "$REPORT_PROG" <<<"$RESULT")"
check_rc "$?"

BAD="$(jq -r '.bad' <<<"$REPORT")"
check_rc "$?"
EXIT_CODE="$(jq -r '.exit' <<<"$REPORT")"
check_rc "$?"

LINES_OUT="$(jq -r '.lines[]' <<<"$REPORT")"
check_rc "$?"
printf '%s\n' "$LINES_OUT"

if [[ "$BAD" -gt 0 ]]; then
  echo "warning: skipped $BAD malformed line(s)" >&2
fi

exit "$EXIT_CODE"
