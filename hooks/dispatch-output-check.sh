#!/usr/bin/env bash
# dispatch-output-check.sh -- PostToolUse (Agent) and SubagentStop hook.
#
# Joins the two events of one subagent dispatch by agent id and appends one
# JSON record line per pairing to $STATE/dispatch-check-records.jsonl, where
# STATE is $DISPATCH_CHECK_STATE_DIR (default $CLAUDE_PROJECT_DIR/.claude).
# PostToolUse carries the agent id as tool_response.agentId and SubagentStop
# as agent_id. Either event can arrive first: the first one is parked as
# $STATE/.dispatch-check-pending/<agent id>; the second claims it with an
# atomic mv and writes the record. A SubagentStop with no PostToolUse never
# produces a record. Parked files older than 1 hour are swept on every run.
#
# The dispatch message lines `Dispatch id:`, `Output path:` and `Source path:`
# are read from tool_input.prompt (each optional). The checks are:
# - the Output path file exists and is readable, and its first line carries
#   the dispatch id;
# - the output (that file, else the last assistant message) has a line for
#   each field the agent template declares as output-fields;
# - the quotes check: each quote the template declares as output-quotes must
#   occur in the file named by the `Source path:` line, both normalized
#   (markup removed, whitespace collapsed).
# Each check appends to the failed list; the verdict is fail when the list is
# non-empty. A check that has nothing to run adds a note to the record
# instead: "no template" without a template, "no declarations" when the
# template declares neither key, and "ownership not checked" for an Output
# path with no Dispatch id. A quotes check that cannot read its source, or
# whose source ends mid-sentence, fails instead.
#
# Fail closed, never block: the hook always exits 0. Its stdout is empty
# except for the line described under "Surfacing a failure". Missing jq,
# unparseable stdin or a payload that is not a JSON object writes a message
# to stderr and a fail record. A records file that cannot be written gives
# the stderr message `cannot write records file` for a paired record only;
# on the fail-closed path a failed write adds no output of its own.
#
# Surfacing a failure: when PostToolUse is the second event and the record's
# verdict is fail, stdout gets one compact JSON line, a hookSpecificOutput
# with additionalContext "Dispatch output check failed (agent <id>): <failed
# strings joined with "; ">". That line is printed even when the records file
# cannot be written. A pass, a SubagentStop second event, a run that only
# parks and every fail-closed path print nothing.
#
# The agent template for a dispatch is $DISPATCH_CHECK_AGENTS_DIR/<type>.md;
# the directory defaults to ${CLAUDE_PLUGIN_ROOT}/agents. With neither set
# there is no template and the fields check and the quotes check are skipped
# with the note "no template".

STATE="${DISPATCH_CHECK_STATE_DIR:-${CLAUDE_PROJECT_DIR:-.}/.claude}"
RECORDS="$STATE/dispatch-check-records.jsonl"
PENDING="$STATE/.dispatch-check-pending"
if (( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 2) )); then
  TZ=UTC0 printf -v now '%(%Y-%m-%dT%H:%M:%SZ)T' -1
else
  now="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
fi

HAS_JQ=0

# --- read payload -----------------------------------------------------------

# Reads one line-count-framed string from fd 3 into $_frame_val.
read_framed() {
  local count first=1 line
  IFS= read -r count <&3 || return 1
  _frame_val=""
  while (( count > 0 )); do
    IFS= read -r line <&3 || return 1
    if (( first )); then
      _frame_val="$line"
      first=0
    else
      _frame_val+=$'\n'"$line"
    fi
    (( count-- ))
  done
}

# Parses and validates a JSON payload in one jq invocation, populating the
# _p_* scalars (_p_event, _p_id, _p_build_ok, _p_cwd, _p_prompt, _p_type,
# _p_last_msg). Returns 0 on valid object shape, 2 on non-object or invalid
# join field types, or another non-zero status on invalid JSON syntax.
parse_payload() {
  local raw="$1" out rc=0
  _p_event="" _p_id="" _p_build_ok="0" _p_cwd="" _p_prompt="" _p_type="unknown" _p_last_msg=""

  out="$(jq -s -j '
    def fail($code; $msg): ($msg | halt_error($code));
    def str_or($d):
      if . == null then $d
      elif type == "string" then .
      else fail(2; "bad type")
      end;
    def try_str_or($d):
      if . == null then $d
      elif type == "string" then .
      else error("bad type")
      end;
    def emit($v):
      if $v == "" then "0\n"
      else ($v | split("\n")) as $lines | "\($lines | length)\n\($v)\n"
      end;

    if length != 1 or (.[0] | type) != "object" then
      fail(2; "not object")
    else
      .[0] |
      (.hook_event_name | str_or("")) as $ev |
      (if $ev == "SubagentStop" then
         ["", (.agent_id | str_or(""))]
       elif $ev == "PostToolUse" then
         (.tool_name | str_or("")) as $tool |
         if $tool == "Agent" then
           if .tool_response == null then [$tool, ""]
           elif (.tool_response | type) == "object" then [$tool, (.tool_response.agentId | str_or(""))]
           else fail(2; "bad tool_response")
           end
         else [$tool, ""]
         end
       else ["", ""]
       end) as $meta |
      ($meta[0]) as $tool |
      ($meta[1]) as $id |
      (try
        (if $ev == "PostToolUse" and $tool == "Agent" and $id != "" then
           (.cwd | try_str_or("")) as $cwd |
           (if .tool_input == null then ["", "unknown"]
            elif (.tool_input | type) == "object" then
              [(.tool_input.prompt | try_str_or("")), (.tool_input.subagent_type | try_str_or("unknown"))]
            else error("bad tool_input")
            end) as $ti |
           ["1", $cwd, $ti[0], $ti[1], ""]
         elif $ev == "SubagentStop" and $id != "" then
           ["1", (.cwd | try_str_or("")), "", "unknown", (.last_assistant_message | try_str_or(""))]
         else
           ["1", "", "", "unknown", ""]
         end)
       catch ["0", "", "", "unknown", ""]) as $b |
      emit($ev) + emit($id) + $b[0] + "\n" + emit($b[1]) + emit($b[2]) + emit($b[3]) + emit($b[4]) + "X"
    end
  ' <<<"$raw" 2>/dev/null)" || rc=$?

  [[ "$rc" -ne 0 ]] && return "$rc"
  [[ "$out" != *X ]] && return 2

  exec 3<<<"${out%X}"
  read_framed; _p_event="$_frame_val"
  read_framed; _p_id="$_frame_val"
  IFS= read -r _p_build_ok <&3 || true
  read_framed; _p_cwd="$_frame_val"
  read_framed; _p_prompt="$_frame_val"
  read_framed; _p_type="$_frame_val"
  read_framed; _p_last_msg="$_frame_val"
  exec 3<&-

  [[ "$_p_id" == */* ]] && _p_id=""
  return 0
}

# Sets REPLY to the first line of the dispatch message $1 that starts with the
# label $2 followed by `:`, with the label, carriage returns and surrounding
# blanks removed.
message_line() {
  local prefix="$2:" line val
  REPLY=""
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line//$'\r'/}"
    if [[ "$line" == "$prefix"* ]]; then
      val="${line#"$prefix"}"
      while [[ -n "$val" && "${val:0:1}" == [[:space:]] ]]; do
        val="${val#?}"
      done
      while [[ -n "$val" && "${val: -1}" == [[:space:]] ]]; do
        val="${val%?}"
      done
      REPLY="$val"
      return 0
    fi
  done <<<"$1"
}

# --- park and claim ---------------------------------------------------------

sweep_stale_pending() {
  find "$PENDING" -type f -mmin +60 -delete 2>/dev/null
}

# Parks the payload at $PENDING/<id> with an atomic create-if-absent (ln
# fails when the name exists). Uses the file $3 for staging and removes it.
park_payload() {
  local payload="$1" id="$2" staging="$3" status
  printf '%s' "$payload" >"$staging" && ln "$staging" "$PENDING/$id" 2>/dev/null
  status=$?
  rm -f "$staging"
  return "$status"
}

# Claims the parked event using $3 as a temporary/staging file, parses it
# via parse_payload (leaving its fields in _p_*), and removes $3. With none
# parked, parks ours; losing that race, or re-parking over a duplicate of our
# own kind while the slot filled meanwhile, means the other event is now
# parked: claim again, up to 3 attempts. Returns 0 only when a parked event of
# the other kind was claimed.
claim_parked() {
  local payload="$1" id="$2" claim="$3" cur_event="$4" parked
  for _ in 1 2 3; do
    if mv "$PENDING/$id" "$claim" 2>/dev/null; then
      parked=""
      { parked="$(<"$claim")"; } 2>/dev/null
      rm -f "$claim"
      if ! parse_payload "$parked"; then
        _p_event=""
        _p_build_ok="0"
      fi
      if [[ "$_p_event" != "$cur_event" ]]; then
        return 0
      fi
      # A duplicate of the parked kind: replace it with ours.
    fi
    park_payload "$payload" "$id" "$claim" && return 1
  done
  return 1
}

# --- build and append record ------------------------------------------------

# True when the path still holds an unfilled template placeholder.
has_placeholder() {
  [[ "$1" == *[\{\}\<\>]* ]]
}

# resolve_path PATH CWD: sets REPLY to PATH as is when absolute, else under CWD.
resolve_path() {
  if [[ "$1" == /* ]]; then
    REPLY="$1"
  else
    REPLY="$2/$1"
  fi
}

# resolve_output_file PATH CWD: sets REPLY to the resolved path when PATH has
# no placeholder and names an existing regular file; else clears REPLY and
# returns 1.
resolve_output_file() {
  REPLY=""
  has_placeholder "$1" && return 1
  resolve_path "$1" "$2"
  [[ -f "$REPLY" ]] || {
    REPLY=""
    return 1
  }
}

# add_note TEXT: appends TEXT to the "note" of the caller, with "; " between.
add_note() {
  note="${note:+$note; }$1"
}

# Each check takes its inputs as arguments and appends its failure strings to
# the array "failed" of the caller.
check_output_path() {
  local path="$1" cwd="$2"
  [[ -z "$path" ]] && return 0
  if has_placeholder "$path"; then
    failed+=("output path has a placeholder: $path")
    return 0
  fi
  resolve_path "$path" "$cwd"
  if [[ ! -f "$REPLY" ]]; then
    failed+=("output file missing: $path")
  fi
}

# True when the literal string $2 occurs in $1 not adjacent to a letter or
# digit on either side.
has_whole_token() {
  local rest="$1" id="$2" prev="" before after left
  while [[ "$rest" == *"$id"* ]]; do
    before="${rest%%"$id"*}"
    after="${rest#*"$id"}"
    left="${before: -1}"
    [[ -z "$before" ]] && left="$prev"
    if [[ ! "$left" =~ [[:alnum:]] && ! "${after:0:1}" =~ [[:alnum:]] ]]; then
      return 0
    fi
    prev="${id:0:1}"
    rest="${id:1}${after}"
  done
  return 1
}

# Fails an existing regular file at a path without a placeholder that cannot
# be read. The one place that reports it, with or without a dispatch id.
check_output_readable() {
  local path="$1" cwd="$2" full
  [[ -z "$path" ]] && return 0
  resolve_output_file "$path" "$cwd" || return 0
  full="$REPLY"
  [[ -r "$full" ]] || failed+=("output file is not readable: $path")
}

# Checks that the first line of the output file carries the dispatch id.
# Runs only for a readable existing regular file at a path without a
# placeholder.
check_output_owner() {
  local path="$1" cwd="$2" id="$3" full first=""
  [[ -z "$path" || -z "$id" ]] && return 0
  resolve_output_file "$path" "$cwd" || return 0
  full="$REPLY"
  [[ -r "$full" ]] || return 0
  IFS= read -r first <"$full" || true
  if [[ ! "$first" =~ [^[:space:]] ]]; then
    failed+=("output first line is empty: $path")
  elif ! has_whole_token "$first" "$id"; then
    failed+=("output first line lacks Dispatch id $id")
  fi
}

# Status codes of frontmatter declaration parsing.
readonly DECL_NO_TEMPLATE=1 DECL_NO_DECLARATION=2 DECL_MALFORMED=3

# validate_decl_line KEY LINE OPEN CLOSED COUNT: validates a matched
# frontmatter line and returns DECL_NO_DECLARATION, DECL_MALFORMED, or 0
# with REPLY set to the unquoted pipe-separated value.
validate_decl_line() {
  local key="$1" line="$2" open="$3" closed="$4" count="$5" val
  REPLY=""
  [[ "$count" -eq 0 ]] && return "$DECL_NO_DECLARATION"
  [[ "$open" -eq 1 && "$closed" -eq 0 ]] && return "$DECL_MALFORMED"
  [[ "$count" -gt 1 ]] && return "$DECL_MALFORMED"
  val="${line#"$key:"}"
  while [[ -n "$val" && "${val:0:1}" == [[:space:]] ]]; do
    val="${val#?}"
  done
  while [[ -n "$val" && "${val: -1}" == [[:space:]] ]]; do
    val="${val%?}"
  done
  if [[ "$val" != \"*\" || ${#val} -lt 3 ]]; then
    return "$DECL_MALFORMED"
  fi
  val="${val#\"}"
  val="${val%\"}"
  [[ "$val" == *\"* ]] && return "$DECL_MALFORMED"
  if [[ "$val" == '|'* || "$val" == *'|' || "$val" == *'||'* ||
    "$val" == [[:blank:]]* || "$val" == *[[:blank:]] ||
    "$val" == *[[:blank:]]\|* || "$val" == *\|[[:blank:]]* ]]; then
    return "$DECL_MALFORMED"
  fi
  REPLY="$val"
  return 0
}

# load_template_declarations TYPE: reads frontmatter of TYPE's template once
# (bash 3.2 safe, scalar cache) and populates _decl_fields_* and
# _decl_quotes_*.
load_template_declarations() {
  local type="${1##*:}"
  local dir="${DISPATCH_CHECK_AGENTS_DIR:-${CLAUDE_PLUGIN_ROOT:+$CLAUDE_PLUGIN_ROOT/agents}}"
  local file line rest open=0 closed=0 line_no=0
  local f_count=0 f_line="" q_count=0 q_line=""

  _decl_fields_status="$DECL_NO_TEMPLATE"
  _decl_fields_val=""
  _decl_quotes_status="$DECL_NO_TEMPLATE"
  _decl_quotes_val=""

  if [[ -z "$dir" || -z "$type" || "$type" == */* || "$type" == *..* ]]; then
    return 0
  fi
  file="$dir/$type.md"
  [[ -f "$file" && -r "$file" ]] || return 0

  while IFS= read -r line || [[ -n "$line" ]]; do
    line_no=$((line_no + 1))
    line="${line//$'\r'/}"
    rest="${line#---}"
    if [[ "$line_no" -eq 1 ]]; then
      if [[ "$line" == ---* && -z "${rest//[[:space:]]/}" ]]; then
        open=1
        continue
      fi
      break
    fi
    if [[ "$line" == ---* && -z "${rest//[[:space:]]/}" ]]; then
      closed=1
      break
    fi
    if [[ "$line" == output-fields:* ]]; then
      f_count=$((f_count + 1))
      f_line="$line"
    elif [[ "$line" == output-quotes:* ]]; then
      q_count=$((q_count + 1))
      q_line="$line"
    fi
  done <"$file"

  _decl_fields_status=0
  validate_decl_line "output-fields" "$f_line" "$open" "$closed" "$f_count" || _decl_fields_status=$?
  _decl_fields_val="$REPLY"

  _decl_quotes_status=0
  validate_decl_line "output-quotes" "$q_line" "$open" "$closed" "$q_count" || _decl_quotes_status=$?
  _decl_quotes_val="$REPLY"
}

# Adds the record note from the cached declarations: "no template" when there
# is no template, "no declarations" when the template declares neither key.
note_declarations() {
  if [[ "$_decl_fields_status" -eq "$DECL_NO_TEMPLATE" ]]; then
    add_note "no template"
  elif [[ "$_decl_fields_status" -eq "$DECL_NO_DECLARATION" &&
    "$_decl_quotes_status" -eq "$DECL_NO_DECLARATION" ]]; then
    add_note "no declarations"
  fi
}

# load_declaration KEY TYPE: sets the array "items" of the caller to the
# cached items declared for KEY in the template for TYPE. A malformed
# declaration appends its failure to "failed" of the caller. Returns 1 when
# there is nothing to check: no template, no declaration or a malformed one.
load_declaration() {
  local key="$1" type="$2" declared status
  if [[ "$key" == "output-fields" ]]; then
    status="$_decl_fields_status"
    declared="$_decl_fields_val"
  else
    status="$_decl_quotes_status"
    declared="$_decl_quotes_val"
  fi
  if [[ "$status" -ne 0 ]]; then
    [[ "$status" -eq "$DECL_MALFORMED" ]] &&
      failed+=("$key line is malformed in ${type##*:}.md")
    return 1
  fi
  IFS='|' read -r -a items <<<"$declared"
}

# True when some line of $1 starts, after optional spaces or tabs, with the
# literal text $2.
has_line_starting_with() {
  local field="$2" row
  while IFS= read -r row || [[ -n "$row" ]]; do
    while [[ "${row:0:1}" == " " || "${row:0:1}" == $'\t' ]]; do
      row="${row#?}"
    done
    [[ "$row" == "$field"* ]] && return 0
  done <<<"$1"
  return 1
}

# Checks the output fields the template of the dispatch type declares. The
# text is the output file when there is an Output path line, else the last
# assistant message; a missing or unreadable output file is reported by
# check_output_path and check_output_readable, so this check adds nothing.
# Appends to "failed" of the caller.
check_declared_fields() {
  local type="$1" path="$2" cwd="$3" last_msg="$4" text="" full field
  local -a items
  load_declaration output-fields "$type" || return 0
  if [[ -n "$path" ]]; then
    resolve_output_file "$path" "$cwd" || return 0
    full="$REPLY"
    [[ -r "$full" ]] || return 0
    { text="$(<"$full")"; } 2>/dev/null || return 0
  else
    text="$last_msg"
  fi
  for field in "${items[@]}"; do
    has_line_starting_with "$text" "$field" || failed+=("output lacks required field: $field")
  done
}

# Sets REPLY to $1 as one normalized line: newlines and carriage returns
# become spaces, markup (`<` followed by a letter, `/` or `!`, up to the
# next `>`) is removed, runs of spaces and tabs collapse to one space, ends
# are trimmed. Case is kept.
normalize_str() {
  local s="$1" re='<[A-Za-z/!][^>]*>' out="" m
  s="${s//$'\r'/ }"
  s="${s//$'\n'/ }"
  if [[ "$s" == *\<* ]]; then
    if [[ ${#s} -gt 4096 ]]; then
      s="$(sed -E 's/<[A-Za-z\/!][^>]*>//g' <<<"$s")"
    else
      while [[ "$s" =~ $re ]]; do
        m="${BASH_REMATCH[0]}"
        out+="${s%%"$m"*}"
        s="${s#*"$m"}"
      done
      s="${out}${s}"
    fi
  fi
  s="${s//$'\t'/ }"
  while [[ "$s" == *'  '* ]]; do
    s="${s//  / }"
  done
  s="${s# }"
  s="${s% }"
  REPLY="$s"
}

# Sets "source_text" of the caller to the normalized text of the source file.
# Returns 1 after adding a failure to "failed" when the file cannot supply
# text: no path, a placeholder, missing, unreadable or empty.
read_quote_source() {
  local path="$1" cwd="$2" full raw=""
  if [[ -z "$path" ]]; then
    failed+=("no source path for declared quotes")
    return 1
  fi
  if has_placeholder "$path"; then
    failed+=("source path has a placeholder: $path")
    return 1
  fi
  resolve_path "$path" "$cwd"
  full="$REPLY"
  if [[ ! -f "$full" ]]; then
    failed+=("source file missing: $path")
    return 1
  fi
  if [[ ! -r "$full" ]]; then
    failed+=("source file is not readable: $path")
    return 1
  fi
  { raw="$(<"$full")"; } 2>/dev/null
  normalize_str "$raw"
  source_text="$REPLY"
  if [[ -z "$source_text" ]]; then
    failed+=("source file is empty: $path")
    return 1
  fi
}

# Fails a source whose normalized text does not end in one of . ! ? : ) " `
# ] } * _ (matched as literal text). Appends to "failed" of the caller.
check_source_complete() {
  local last="${1: -1}" allowed='.!?:)"`]}*_'
  [[ "$allowed" == *"$last"* ]] || failed+=("source truncated: $2")
}

# Checks that every output quote the template of the dispatch type declares
# occurs, normalized, as a literal substring of the normalized source file.
# It also fails a source that looks truncated, through check_source_complete.
# Appends to "failed" of the caller.
check_declared_quotes() {
  local type="$1" source_path="$2" cwd="$3" source_text quote norm
  local -a items
  load_declaration output-quotes "$type" || return 0
  read_quote_source "$source_path" "$cwd" || return 0
  check_source_complete "$source_text" "$source_path"
  for quote in "${items[@]}"; do
    normalize_str "$quote"
    norm="$REPLY"
    if [[ -z "$norm" || "$source_text" != *"$norm"* ]]; then
      failed+=("output quote not found in source: $quote")
    fi
  done
}

# build_record ID EMIT_CTX: reads post_* and stop_* variables set by main,
# sets caller's "record" and "failure_ctx" in a single jq invocation.
# Returns 1 when payload shape is bad.
build_record() {
  local id="$1" emit_ctx="$2"
  local dispatch_id output_path source_path cwd note="" jq_out
  local -a failed=()

  [[ "$post_build_ok" != "1" || "$stop_build_ok" != "1" ]] && return 1

  message_line "$post_prompt" 'Dispatch id'; dispatch_id="$REPLY"
  message_line "$post_prompt" 'Output path'; output_path="$REPLY"
  message_line "$post_prompt" 'Source path'; source_path="$REPLY"

  cwd="${stop_cwd:-${post_cwd:-.}}"
  check_output_path "$output_path" "$cwd"
  check_output_readable "$output_path" "$cwd"
  check_output_owner "$output_path" "$cwd" "$dispatch_id"
  [[ -n "$output_path" && -z "$dispatch_id" ]] && note="ownership not checked"

  load_template_declarations "$post_type"
  note_declarations
  check_declared_fields "$post_type" "$output_path" "$cwd" "$stop_last_msg"
  check_declared_quotes "$post_type" "$source_path" "$cwd"

  jq_out="$(printf '%s\n' "${failed[@]}" | jq -n -c -R --arg d "$dispatch_id" --arg a "$id" \
    --arg s "$post_type" --arg o "$output_path" --arg t "$now" --arg n "$note" \
    --arg emit "$emit_ctx" \
    '[inputs | select(. != "")] as $f
     | ({dispatch_id:$d,agent_id:$a,subagent_type:$s,
         verdict:(if ($f | length) > 0 then "fail" else "pass" end),failed:$f,time:$t}
        | if $o == "" then . else .output_path = $o end
        | if $n == "" then . else .note = $n end) as $rec
     | $rec,
       if ($emit == "1") and ($rec.verdict == "fail") then
         {hookSpecificOutput:{hookEventName:"PostToolUse",
           additionalContext:("Dispatch output check failed (agent " + $rec.agent_id
             + "): " + ($rec.failed | join("; ")))}}
       else empty end' 2>/dev/null)" || return 1

  {
    IFS= read -r record || true
    IFS= read -r failure_ctx || true
  } <<<"$jq_out"
}

append_record() {
  if ! { printf '%s\n' "$1" >>"$RECORDS"; } 2>/dev/null; then
    echo "dispatch-output-check: cannot write records file" >&2
  fi
}

# --- fail closed ------------------------------------------------------------

# fail_closed MESSAGE REASON [AGENT_ID]: one stderr line, one fail record.
# With an agent id the record also carries agent_id, dispatch_id and
# subagent_type. A failed write adds no output of its own.
fail_closed() {
  local message="$1" reason="$2" agent_id="${3:-}" record
  echo "dispatch-output-check: $message" >&2
  if [[ "$HAS_JQ" -eq 1 ]]; then
    record="$(jq -n -c --arg r "$reason" --arg t "$now" --arg a "$agent_id" \
      '{verdict:"fail",failed:[$r],time:$t}
       | if $a == "" then . else {dispatch_id:"",agent_id:$a,subagent_type:"unknown"} + . end' 2>/dev/null)"
  else
    record="$(printf '{"verdict":"fail","failed":["%s"],"time":"%s"}' "$reason" "$now")"
  fi
  { printf '%s\n' "$record" >>"$RECORDS"; } 2>/dev/null
}

# --- main -------------------------------------------------------------------

main() {
  local payload="" rc=0 claim emit_ctx="0" had_pending=1
  local cur_event cur_id cur_build_ok cur_cwd cur_prompt cur_type cur_last_msg
  local post_build_ok post_cwd post_prompt post_type
  local stop_build_ok stop_cwd stop_last_msg
  local record="" failure_ctx=""

  IFS= read -r -d '' payload || true
  if [[ ! -d "$PENDING" ]]; then
    had_pending=0
    mkdir -p "$PENDING" 2>/dev/null
  fi
  if [[ ! -d "$PENDING" || ! -w "$PENDING" ]]; then
    echo "dispatch-output-check: state dir $PENDING is not a writable directory" >&2
    return 0
  fi
  (( had_pending )) && sweep_stale_pending

  if ! command -v jq >/dev/null 2>&1; then
    fail_closed "jq not found; cannot check dispatch" "jq missing"
    return 0
  fi
  HAS_JQ=1

  parse_payload "$payload" || rc=$?
  if [[ "$rc" -ne 0 ]]; then
    if [[ "$rc" -eq 2 ]]; then
      fail_closed "stdin is not a JSON object" "bad payload"
    else
      fail_closed "stdin is not valid JSON" "bad json"
    fi
    return 0
  fi

  [[ -z "$_p_id" ]] && return 0
  cur_event="$_p_event"
  cur_id="$_p_id"
  cur_build_ok="$_p_build_ok"
  cur_cwd="$_p_cwd"
  cur_prompt="$_p_prompt"
  cur_type="$_p_type"
  cur_last_msg="$_p_last_msg"

  claim="$PENDING/$cur_id.claim.$$"
  claim_parked "$payload" "$cur_id" "$claim" "$cur_event" || return 0

  if [[ "$cur_event" == "SubagentStop" ]]; then
    post_build_ok="$_p_build_ok"
    post_cwd="$_p_cwd"
    post_prompt="$_p_prompt"
    post_type="$_p_type"
    stop_build_ok="$cur_build_ok"
    stop_cwd="$cur_cwd"
    stop_last_msg="$cur_last_msg"
  else
    emit_ctx="1"
    post_build_ok="$cur_build_ok"
    post_cwd="$cur_cwd"
    post_prompt="$cur_prompt"
    post_type="$cur_type"
    stop_build_ok="$_p_build_ok"
    stop_cwd="$_p_cwd"
    stop_last_msg="$_p_last_msg"
  fi

  build_record "$cur_id" "$emit_ctx" || {
    fail_closed "bad payload" "bad payload" "$cur_id"
    return 0
  }
  append_record "$record"
  [[ -n "$failure_ctx" ]] && printf '%s\n' "$failure_ctx"
  return 0
}

main
exit 0
