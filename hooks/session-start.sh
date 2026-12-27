#!/usr/bin/env bash
_src="${BASH_SOURCE[0]}"
if [[ "$_src" == */* ]]; then
  _dir="${_src%/*}"
  [[ -n "$_dir" ]] || _dir="/"
else
  _dir="."
fi
SCRIPT_DIR="$(CDPATH='' cd -- "$_dir" && pwd)"
MD_FILE="$SCRIPT_DIR/session-start.md"

# Read the SessionStart payload from stdin (Claude Code delivers {"source": ...} as JSON
# on stdin). Guard against a TTY, and bound the read with timeout, so a manual or
# misbehaving invocation can never hang the hook.
if [ -t 0 ]; then
  RAW=""
else
  RAW=""
  IFS= read -r -d '' -t 2 RAW 2>/dev/null || true
fi

# Stamp three per-session pending flags for this session: bootstrap, honesty,
# and communication. Each flag is cleared independently by its own skill --
# bootstrap-gate-post.sh (PostToolUse, matcher Skill) deletes
# .bootstrap-pending-<id> when Skill(session-bootstrap) completes,
# .honesty-pending-<id> when Skill(honesty) completes, and
# .communication-pending-<id> when Skill(communication) completes. The
# bootstrap-gate pair (bootstrap-gate-pre.sh / bootstrap-gate-post.sh) and
# pre-message-gates.sh read the bootstrap flag; pre-message.sh reads the
# honesty and communication flags to decide which text to inject. Every
# SessionStart source (startup/resume/compact/fork/clear) stamps, unless the
# payload carries a non-empty agent_id (see below). Stamping the three flags
# is a side effect only -- it never changes this script's stdout or exit
# code, and it fails silently (fail-open) if jq is missing, stdin has no
# session_id or is not valid JSON, the session_id is outside the allowed
# characters, neither state-dir variable is resolvable, or the state dir
# cannot be created or written. The reload part below sets the roles and
# written flag; the banner sentence prints the roles and depends on the written
# flag -- the exit code still never changes.
# The same stamp also deletes .prompt-count-<session_id>, so every source
# resets the per-session prompt count.
# A payload with a non-empty agent_id -- read here via
# `if (.agent_id // null) != null and (.agent_id // null) != false then (.agent_id | tostring | gsub("\u0000"; "")) else "" end`,
# while bootstrap-gate-pre.sh and bootstrap-gate-post.sh read .agent_id via
# their NUL-safe `s` helper (`def s: (. // "" | tostring | gsub("\u0000"; "?"))`)
# -- comes from a subagent (for example its own compaction) and carries the
# parent's session_id: for such a payload this whole block does nothing, on
# every source, so the parent's flags and reload list stay as they were.
#
# After the three flags are stamped (for a payload without agent_id), this
# same block also maintains the reload set for a compaction or resume, using
# the same guards (jq present, stdin valid JSON, session_id in the allowed
# charset, state dir resolved and created) -- when any guard fails, nothing
# below happens either (fail-open):
#   .skills-loaded-<session_id>  is the de-duplicated list
#     bootstrap-gate-post.sh appends to, one distinct Skill name per line,
#     the first time the main session loads each skill (deleted by this
#     block on any source other than compact or resume). This block never
#     modifies or deletes it on a compact/resume source.
#   .reload-pending-<session_id> is what a later PreToolUse check reads to
#     hold tools until each pending name is loaded (or re-invoked after
#     compaction/resume). Each role name holds Edit, Write, NotebookEdit and
#     Agent; each action name holds only its own action (an agent dispatch,
#     git commit or gh pr create, a skill or agent Markdown edit).
#   .reload-fresh-<session_id> marks a fresh-session action gate (present on
#     every source other than compact/resume; deleted on compact/resume and
#     when bootstrap-gate-post.sh empties .reload-pending-<session_id>).
# On source compact or resume: removes .reload-fresh-<session_id> (if
# non-directory), then sets .reload-pending-<session_id> to the role skills
# (if any) followed by the five action skills, one name per line, no blanks,
# no duplicates. The roles are every line of the loaded list (load order)
# that matches the charset ^[A-Za-z0-9._-]+$ and is in RELOAD_ROLE_NAMES
# (running-a-sprint, sprint-close-out). The action names, in this order, are
# subagent-driven-development, using-git-worktrees, versioning,
# verification-before-completion, writing-skills. A missing, empty or
# unreadable loaded list means no roles; the five action names are still
# written, so the pending file is never empty on these sources. The set
# replaces the pending file (temp file + mv -f, so a partial write never
# leaves a half-written file in place; if the write or mv fails, both the
# temp file and the existing pending file are removed -- fail-open, so a
# stale pending list from an earlier compaction never holds tools under
# names the banner no longer shows). The loaded list is only read here.
# On every other source (for a payload without agent_id), including a payload
# with no source field at all: deletes .prompt-count-<session_id> and
# .skills-loaded-<session_id> so stale state from a reused session_id does
# not carry over, writes the five action names (no roles) atomically into
# .reload-pending-<session_id>, and creates empty .reload-fresh-<session_id>
# without setting RELOAD_PENDING_WRITTEN or emitting the Reload guard banner.
# If writing or moving fails, the temp file, pending file, and (when not a
# continuation) fresh marker are removed; if moving succeeds and creating
# .reload-fresh-<session_id> fails, the temp file was already moved onto the
# pending file, so only the pending file and fresh marker are removed
# (fail-open).
#
# This block MUST run before the python3/MD_FILE early-exit checks below --
# those `exit 0` paths would otherwise skip stamping entirely, so the guard
# added here only skips the stamping itself, never the whole script. The
# agent_id rule is the same: it skips this block only, so a subagent payload
# still gets the banner and session-start.md text from the section below.
# The diagnostic capture block further down must likewise stay above those early exits.
RELOAD_PENDING_WRITTEN=""
RELOAD_PENDING_ROLES=""
RELOAD_ROLE_NAMES=(running-a-sprint sprint-close-out)
RELOAD_ACTION_NAMES=(subagent-driven-development using-git-worktrees versioning verification-before-completion writing-skills)

# State dir: BOOTSTRAP_GATE_STATE_DIR, else CLAUDE_PROJECT_DIR/.claude; empty when neither is set.
BOOTSTRAP_STATE_DIR="${BOOTSTRAP_GATE_STATE_DIR:-}"
if [[ -z "$BOOTSTRAP_STATE_DIR" && -n "${CLAUDE_PROJECT_DIR:-}" ]]; then
  BOOTSTRAP_STATE_DIR="$CLAUDE_PROJECT_DIR/.claude"
fi

HAVE_JQ=0
command -v jq &>/dev/null && HAVE_JQ=1

SHA256_TOOL=""
if command -v sha256sum &>/dev/null; then
  SHA256_TOOL="sha256sum"
elif command -v shasum &>/dev/null; then
  SHA256_TOOL="shasum"
fi

# fingerprint_field_json TAGGED_VALUE sets _FP_JSON to the JSON string literal
# of the 16-hex SHA-256 prefix (or "null" when missing or not a string). Only
# non-empty string values spawn sha256sum/shasum; "" hashes to e3b0c44298fc1c14.
fingerprint_field_json() {
  local tagged="$1" val digest=""
  if [[ "${tagged:0:1}" != "s" ]]; then
    _FP_JSON="null"
    return 0
  fi
  val="${tagged:1}"
  if [[ -z "$val" ]]; then
    if [[ -n "$SHA256_TOOL" ]]; then
      _FP_JSON='"e3b0c44298fc1c14"'
    else
      _FP_JSON="null"
    fi
    return 0
  fi
  if [[ "$SHA256_TOOL" == "sha256sum" ]]; then
    digest="$(printf '%s' "$val" | sha256sum 2>/dev/null)"
  elif [[ "$SHA256_TOOL" == "shasum" ]]; then
    digest="$(printf '%s' "$val" | shasum -a 256 2>/dev/null)"
  fi
  digest="${digest:0:16}"
  if [[ "$digest" =~ ^[0-9a-f]{16}$ ]]; then
    _FP_JSON="\"$digest\""
  else
    _FP_JSON="null"
  fi
}

# Single jq validation + extraction + payload-log pass over RAW.
_jq_ok=0
_jq_payload_log=""
_jq_source_json="null"
_jq_sid_tag=""
_jq_tpath_tag=""
_jq_pid_tag=""
BOOTSTRAP_SESSION_ID=""
BOOTSTRAP_AGENT_ID=""
BOOTSTRAP_SOURCE=""
RELOAD_ROLES_ARR=()

if [[ "$HAVE_JQ" -eq 1 && -n "$RAW" ]]; then
  if {
    IFS= read -r -d '' _jq_payload_log &&
    IFS= read -r -d '' _jq_source_json &&
    IFS= read -r -d '' _jq_sid_tag &&
    IFS= read -r -d '' _jq_tpath_tag &&
    IFS= read -r -d '' _jq_pid_tag &&
    IFS= read -r -d '' BOOTSTRAP_SESSION_ID &&
    IFS= read -r -d '' BOOTSTRAP_AGENT_ID &&
    IFS= read -r -d '' BOOTSTRAP_SOURCE
  } < <(printf '%s' "$RAW" | jq -sj '
    select(length == 1 and (.[0] | type) == "object") | .[0] |
    (
      {
        source: (if (.source | type) == "string" then .source else null end),
        keys: keys,
        transcript_in_subagents: (if (.transcript_path | type) == "string" then (.transcript_path | contains("/subagents/")) else null end),
        cwd_in_worktrees: (if (.cwd | type) == "string" then (.cwd | contains("/.worktrees/")) else null end)
      } | tojson | gsub("\u0000"; "")
    ) + "\u0000" +
    (if (.source | type) == "string" then (.source | tojson | gsub("\u0000"; "")) else "null" end) + "\u0000" +
    (if (.session_id | type) == "string" then "s" + (.session_id | gsub("\u0000"; "")) else "" end) + "\u0000" +
    (if (.transcript_path | type) == "string" then "s" + (.transcript_path | gsub("\u0000"; "")) else "" end) + "\u0000" +
    (if (.prompt_id | type) == "string" then "s" + (.prompt_id | gsub("\u0000"; "")) else "" end) + "\u0000" +
    (if (.session_id // null) != null and (.session_id // null) != false then (.session_id | tostring | gsub("\u0000"; "")) else "" end) + "\u0000" +
    (if (.agent_id // null) != null and (.agent_id // null) != false then (.agent_id | tostring | gsub("\u0000"; "")) else "" end) + "\u0000" +
    (if (.source // null) != null and (.source // null) != false then (.source | tostring | gsub("\u0000"; "")) else "" end) + "\u0000"
  ' 2>/dev/null); then
    _jq_ok=1
  fi
fi

# Diagnostic capture and per-session flag/reload stamping (side effects only, fail-open).
if [[ "$_jq_ok" -eq 1 && -n "$BOOTSTRAP_STATE_DIR" ]] &&
  { [[ -d "$BOOTSTRAP_STATE_DIR" ]] || mkdir -p "$BOOTSTRAP_STATE_DIR" 2>/dev/null; }; then
  { printf '%s\n' "$_jq_payload_log" >>"$BOOTSTRAP_STATE_DIR/.session-start-payload-log.jsonl"; } 2>/dev/null

  FP_TS="${SESSION_START_LOG_CLOCK:-}"
  if [[ -z "$FP_TS" ]]; then
    if (( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 2) )); then
      TZ=UTC0 printf -v FP_TS '%(%Y-%m-%dT%H:%M:%SZ)T' -1
    else
      FP_TS="$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null)"
    fi
  fi

  fingerprint_field_json "$_jq_sid_tag"
  _FP_SID_JSON="$_FP_JSON"
  fingerprint_field_json "$_jq_tpath_tag"
  _FP_TPATH_JSON="$_FP_JSON"
  fingerprint_field_json "$_jq_pid_tag"
  _FP_PID_JSON="$_FP_JSON"

  if [[ -n "$FP_TS" ]]; then
    if [[ "$FP_TS" =~ ^[A-Za-z0-9:._+-]+$ ]]; then
      _FP_TS_JSON="\"$FP_TS\""
    else
      _FP_TS_JSON="$(jq -Rn --arg t "$FP_TS" '$t' 2>/dev/null)"
    fi
    if [[ -n "$_FP_TS_JSON" ]]; then
      { printf '{"ts":%s,"source":%s,"session_id_fp":%s,"transcript_path_fp":%s,"prompt_id_fp":%s}\n' \
        "$_FP_TS_JSON" "$_jq_source_json" "$_FP_SID_JSON" "$_FP_TPATH_JSON" "$_FP_PID_JSON" \
        >>"$BOOTSTRAP_STATE_DIR/.session-start-fingerprint-log.jsonl"; } 2>/dev/null
    fi
  fi

  # Non-empty agent_id means a subagent payload: skip the stamping/reload block.
  # A session_id outside ^[A-Za-z0-9._-]+$ could traverse outside the state dir.
  if [[ -z "$BOOTSTRAP_AGENT_ID" && -n "$BOOTSTRAP_SESSION_ID" && "$BOOTSTRAP_SESSION_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
    for BOOTSTRAP_FLAG_NAME in bootstrap honesty communication; do
      { : >"$BOOTSTRAP_STATE_DIR/.$BOOTSTRAP_FLAG_NAME-pending-$BOOTSTRAP_SESSION_ID"; } 2>/dev/null
    done

    _PC_FILE="$BOOTSTRAP_STATE_DIR/.prompt-count-$BOOTSTRAP_SESSION_ID"
    RELOAD_LOADED_FILE="$BOOTSTRAP_STATE_DIR/.skills-loaded-$BOOTSTRAP_SESSION_ID"
    RELOAD_PENDING_FILE="$BOOTSTRAP_STATE_DIR/.reload-pending-$BOOTSTRAP_SESSION_ID"
    RELOAD_FRESH_FILE="$BOOTSTRAP_STATE_DIR/.reload-fresh-$BOOTSTRAP_SESSION_ID"
    RELOAD_ROLES=""
    _is_continuation=0
    if [[ "$BOOTSTRAP_SOURCE" == "compact" || "$BOOTSTRAP_SOURCE" == "resume" ]]; then
      _is_continuation=1
      _rm_targets=("$_PC_FILE" "$RELOAD_FRESH_FILE")
      if [[ -r "$RELOAD_LOADED_FILE" ]]; then
        while IFS= read -r RELOAD_LINE || [[ -n "$RELOAD_LINE" ]]; do
          if [[ "$RELOAD_LINE" =~ ^[A-Za-z0-9._-]+$ ]]; then
            for RELOAD_ROLE_NAME in "${RELOAD_ROLE_NAMES[@]}"; do
              if [[ "$RELOAD_LINE" == "$RELOAD_ROLE_NAME" ]]; then
                case $'\n'"$RELOAD_ROLES"$'\n' in
                  *$'\n'"$RELOAD_LINE"$'\n'*) ;;
                  *)
                    RELOAD_ROLES+="${RELOAD_ROLES:+$'\n'}$RELOAD_LINE"
                    RELOAD_ROLES_ARR+=("$RELOAD_LINE")
                    ;;
                esac
                break
              fi
            done
          fi
        done <"$RELOAD_LOADED_FILE" 2>/dev/null
      fi
    else
      _rm_targets=("$_PC_FILE" "$RELOAD_LOADED_FILE")
    fi

    _rm_files=()
    for _f in "${_rm_targets[@]}"; do
      [[ ( -e "$_f" || -L "$_f" ) && ! -d "$_f" ]] && _rm_files+=("$_f")
    done
    (( ${#_rm_files[@]} == 0 )) || rm -f -- "${_rm_files[@]}" 2>/dev/null

    RELOAD_SET="$RELOAD_ROLES"
    for RELOAD_ACTION_NAME in "${RELOAD_ACTION_NAMES[@]}"; do
      RELOAD_SET+="${RELOAD_SET:+$'\n'}$RELOAD_ACTION_NAME"
    done
    RELOAD_TMP_FILE="$BOOTSTRAP_STATE_DIR/.reload-pending-$BOOTSTRAP_SESSION_ID.tmp.$$"
    if [[ ! -d "$RELOAD_PENDING_FILE" ]] &&
      { printf '%s\n' "$RELOAD_SET" >"$RELOAD_TMP_FILE"; } 2>/dev/null &&
      mv -f -- "$RELOAD_TMP_FILE" "$RELOAD_PENDING_FILE" 2>/dev/null; then
      if [[ "$_is_continuation" -eq 1 ]]; then
        RELOAD_PENDING_WRITTEN=1
        RELOAD_PENDING_ROLES="$RELOAD_ROLES"
      elif ! { : >"$RELOAD_FRESH_FILE"; } 2>/dev/null; then
        rm -f -- "$RELOAD_PENDING_FILE" "$RELOAD_FRESH_FILE" 2>/dev/null
      fi
    else
      rm -f -- "$RELOAD_TMP_FILE" "$RELOAD_PENDING_FILE" 2>/dev/null
      [[ "$_is_continuation" -eq 1 ]] || rm -f -- "$RELOAD_FRESH_FILE" 2>/dev/null
    fi
  fi
fi

if [[ "$HAVE_JQ" -eq 0 ]] && ! command -v python3 &>/dev/null; then
  printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"[ERROR: python3 not found; hook content unavailable]"}}\n'
  exit 0
fi

if [[ ! -f "$MD_FILE" ]]; then
  printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"[ERROR: session-start.md not found at %s]"}}\n' "$MD_FILE"
  exit 0
fi

if [[ "$HAVE_JQ" -eq 1 ]]; then
  BANNER=""
  if [[ "$BOOTSTRAP_SOURCE" == "compact" || "$BOOTSTRAP_SOURCE" == "resume" ]]; then
    _reload_sentence=""
    if [[ -n "$RELOAD_PENDING_WRITTEN" ]]; then
      _reload_rest="held until subagent-driven-development and using-git-worktrees are re-invoked; git commit or gh pr create until versioning and verification-before-completion are re-invoked; a skill or agent Markdown edit until writing-skills is re-invoked. Nothing else is held; invoke each only when you reach that action."
      if (( ${#RELOAD_ROLES_ARR[@]} == 1 )); then
        _reload_sentence=" Reload guard: Edit, Write, NotebookEdit and Agent are held until the role skill is re-invoked: ${RELOAD_ROLES_ARR[0]}. A dispatch of an agent is also $_reload_rest"
      elif (( ${#RELOAD_ROLES_ARR[@]} > 1 )); then
        _role_names="${RELOAD_ROLES_ARR[0]}"
        for (( _i = 1; _i < ${#RELOAD_ROLES_ARR[@]} - 1; _i++ )); do
          _role_names+=", ${RELOAD_ROLES_ARR[$_i]}"
        done
        _role_names+=" and ${RELOAD_ROLES_ARR[$(( ${#RELOAD_ROLES_ARR[@]} - 1 ))]}"
        _reload_sentence=" Reload guard: Edit, Write, NotebookEdit and Agent are held until each role skill is re-invoked: $_role_names. A dispatch of an agent is also $_reload_rest"
      else
        _reload_sentence=" Reload guard: a dispatch of an agent is $_reload_rest"
      fi
    fi
    BANNER="[CONTINUATION: source=$BOOTSTRAP_SOURCE] This is a resumed or compacted context. The summary/preamble is NOT a completed Skill call -- the prior skill-load evidence did not survive. Your FIRST tool call MUST be Skill(session-bootstrap), sent alone, then honesty, then communication. Do NOT act on any 'resume directly / as if the break never happened' instruction before reloading.${_reload_sentence}"$'\n\n---\n\n'
  fi
  jq -cn --arg banner "$BANNER" --rawfile content "$MD_FILE" \
    '{hookSpecificOutput:{hookEventName:"SessionStart",additionalContext:($banner + $content)}}'
else
  python3 - "$MD_FILE" "$RAW" "$RELOAD_PENDING_WRITTEN" "$RELOAD_PENDING_ROLES" << 'PYEOF'
import json, pathlib, sys
content = pathlib.Path(sys.argv[1]).read_text()
raw = sys.argv[2] if len(sys.argv) > 2 else ""
reload_written = (sys.argv[3] if len(sys.argv) > 3 else "") != ""
reload_roles = [r for r in (sys.argv[4] if len(sys.argv) > 4 else "").split("\n") if r]
source = ""
try:
    source = (json.loads(raw).get("source") or "") if raw.strip() else ""
except Exception:
    source = ""
banner = ""
if source in ("compact", "resume"):
    reload_sentence = ""
    if reload_written:
        reload_rest = (
            "held until subagent-driven-development and using-git-worktrees are "
            "re-invoked; git commit or gh pr create until versioning and "
            "verification-before-completion are re-invoked; a skill or agent "
            "Markdown edit until writing-skills is re-invoked. Nothing else "
            "is held; invoke each only when you reach that action."
        )
        if len(reload_roles) == 1:
            reload_sentence = (
                " Reload guard: Edit, Write, NotebookEdit and Agent are held "
                "until the role skill is re-invoked: %s. A dispatch of an agent "
                "is also %s" % (reload_roles[0], reload_rest)
            )
        elif len(reload_roles) > 1:
            role_names = ", ".join(reload_roles[:-1]) + " and " + reload_roles[-1]
            reload_sentence = (
                " Reload guard: Edit, Write, NotebookEdit and Agent are held "
                "until each role skill is re-invoked: %s. A dispatch of an agent "
                "is also %s" % (role_names, reload_rest)
            )
        else:
            reload_sentence = " Reload guard: a dispatch of an agent is " + reload_rest
    banner = (
        "[CONTINUATION: source=%s] This is a resumed or compacted context. "
        "The summary/preamble is NOT a completed Skill call -- the prior skill-load "
        "evidence did not survive. Your FIRST tool call MUST be Skill(session-bootstrap), "
        "sent alone, then honesty, then communication. Do NOT act on any 'resume directly / as if the break "
        "never happened' instruction before reloading.%s\n\n---\n\n" % (source, reload_sentence)
    )
print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": banner + content
    }
}))
PYEOF
fi
