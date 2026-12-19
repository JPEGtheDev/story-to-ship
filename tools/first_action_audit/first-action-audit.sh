#!/usr/bin/env bash
# first-action-audit.sh -- audits a Claude Code or Antigravity session
# transcript JSONL for bootstrap-first compliance after every context compaction.
#
# Built after a 2026-08-09 incident where a preserved-segment replay
# (pre-compaction tool calls carried into a continuation context) was
# misread as a first-action miss: this script excludes any candidate
# message whose boundary key (Claude Code timestamp or Antigravity
# integer step_index) is not strictly AFTER the compaction boundary that
# opens its window, even if that message appears later in file order.
# Verified CLI transcript schema version: 2.1.220 (Claude Code) and
# Antigravity JSONL transcripts (CHECKPOINT / PLANNER_RESPONSE).
# Each boundary opens a window that runs to the next boundary; the
# script prints one BOUNDARY/listing/VERDICT block per window, in file/step
# order, and exits 1 if any window is a MISS.
#
# Fail LOUD by design: this is an audit tool, the deliberate inverse of this
# repo's fail-open hooks (see hooks/bootstrap-gate-pre.sh). Usage and
# environment problems (missing argument, unreadable/nonexistent file,
# missing jq) exit 2. Content problems (malformed lines, a real miss) never
# exit 2 -- they are reported on stdout/stderr with exit 0 or 1.
#
# Usage: first-action-audit.sh TRANSCRIPT_JSONL [N]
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
# to parse, then auto-detect Claude Code vs Antigravity format.
# - Claude Code: collects system/compact_boundary .timestamp strings in file
#   order and main-thread assistant tool_use entries (dropping any missing a
#   string .timestamp into .bad), windowing strictly by string timestamp.
# - Antigravity: collects DONE SYSTEM CHECKPOINT boundaries and DONE MODEL
#   PLANNER_RESPONSE tool_calls with integer step_index, sorted ascending by
#   step_index, normalizing read_file on skills/<name>/SKILL.md to Skill,
#   and windowing strictly by integer step_index.
# In both modes, candidates not strictly after the first boundary belong to
# no window, and with no boundary one window tagged "none" holds all
# candidates.
# jq program: $-identifiers are jq variables, not shell expansions
# shellcheck disable=SC2016
readonly PARSE_PROG='
def is_int_step: (type == "number") and (. == floor);
def is_agy_entry:
  (type == "object")
  and (
    (.type == "CHECKPOINT")
    or (.type == "PLANNER_RESPONSE")
    or (
      (.source == "SYSTEM" or .source == "MODEL" or .source == "USER")
      and (.step_index | type == "number")
    )
  );
def agy_label($step):
  if (type == "string") and test("\\S") then . else "step-\($step)" end;
def unwrap_json_str:
  if type != "string" then ""
  elif (length >= 2) and startswith("\"") and endswith("\"") then
    (try fromjson catch .) as $d | if ($d | type) == "string" then $d else . end
  else .
  end;
def trim_str: sub("\\A\\s+"; "") | sub("\\s+\\z"; "");
def extract_skill_name:
  unwrap_json_str | trim_str
  | ((try capture("(?:\\A|[/\\\\])skills[/\\\\](?<skill>[A-Za-z0-9._-]+)[/\\\\]SKILL\\.md\\z") catch null) // null)
  | if . == null or .skill == "." or .skill == ".." then null else .skill end;
def normalize_agy_tool:
  if .name == "read_file" then
    (if (.args | type) == "object" then .args.Path else "" end) as $raw_path
    | ($raw_path | extract_skill_name) as $skill
    | if $skill != null then
        {name: "Skill", skill: $skill}
      else
        {name: "read_file", skill: ""}
      end
  else
    {
      name: (.name | if type == "string" and length > 0 then . else "unknown" end),
      skill: ""
    }
  end;
def build_windows($boundaries; $cands):
  ($boundaries | length) as $nb
  | if $nb == 0 then
      [ {boundary: "none", candidates: [ $cands[] | {ts, tools} ]} ]
    else
      ( $cands | map(
          . as $c
          | ( [ range(0; $nb) as $i
                | select($boundaries[$i].key < $c.key) | $i ] ) as $idxs
          | $c + {widx: $idxs[-1]}
        ) ) as $cands_with_widx
      | [ range(0; $nb) as $i
          | { boundary: $boundaries[$i].label,
              candidates: [ $cands_with_widx[] | select(.widx == $i) | {ts, tools} ] } ]
    end;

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
| if ($all | any(is_agy_entry)) then
    ( [ $all[]
        | select(
            (type == "object")
            and (.step_index | is_int_step)
            and .source == "SYSTEM"
            and .type == "CHECKPOINT"
            and .status == "DONE"
          )
        | (.step_index | floor) as $step
        | {key: $step, label: (.created_at | agy_label($step))}
      ] | sort_by(.key) ) as $boundaries
    | ( [ $all[]
          | select(
              (type == "object")
              and (.step_index | is_int_step)
              and .source == "MODEL"
              and .type == "PLANNER_RESPONSE"
              and .status == "DONE"
              and (.tool_calls | type == "array")
              and (.tool_calls | length > 0)
            )
          | (.step_index | floor) as $step
          | [ .tool_calls[] | select(type == "object") | normalize_agy_tool ] as $tools
          | select(($tools | length) > 0)
          | {
              key: $step,
              ts: (.created_at | agy_label($step)),
              tools: $tools
            }
        ] | sort_by(.key) ) as $all_cands
    | {bad: $p1.bad, windows: build_windows($boundaries; $all_cands)}
  else
    ( [ $all[] | select((type=="object") and .type=="system" and .subtype=="compact_boundary")
        | .timestamp | select(type=="string") | {key: ., label: .} ] ) as $boundaries
    | (reduce $all[] as $line (
        {cands: [], bad: $p1.bad};
        if ($line|type)=="object" and ($line.type=="assistant") and ($line.isSidechain != true)
           and (($line.message.content // []) | any(.type=="tool_use")) then
          if ($line.timestamp|type) != "string" then
            .bad += 1
          else
            .cands += [{
              key: $line.timestamp,
              ts: $line.timestamp,
              tools: [ $line.message.content[] | select(.type=="tool_use")
                       | {name: .name, skill: (.input.skill // "")} ]
            }]
          end
        else
          .
        end
      )) as $r
    | {bad: $r.bad, windows: build_windows($boundaries; $r.cands)}
  end
'

RESULT="$(jq -Rn "$PARSE_PROG" "$TRANSCRIPT")"
check_rc "$?"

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
