#!/usr/bin/env bash
# UserPromptSubmit hook: pre-message-gates.sh
#
# Emits the full pre-message-gates.md (including its "## Bootstrap Gate"
# section) while .bootstrap-pending-<session_id> exists in the state dir;
# otherwise emits the shorter pre-message-gates-loaded.md, or nothing at all
# when that file has no non-whitespace content. After 3 main-session prompts
# with no skill load (threshold env SKILL_REFRESH_PROMPT_THRESHOLD, default 3)
# it can also add a one-line refresh advisory; the prompts are counted in
# $STATE_DIR/.prompt-count-<session_id>. The state dir is resolved as
# ${BOOTSTRAP_GATE_STATE_DIR:-$CLAUDE_PROJECT_DIR/.claude}. Any ambiguity --
# jq missing, empty or invalid stdin JSON, a missing or malformed
# session_id, an unresolved state dir, a state dir that does not exist, or
# a missing loaded file -- falls back to the full text. Some cases go the
# other way (see Documented limitation in README.md in this directory); one
# is a state dir that exists but cannot be written: it gets no flag from
# session-start.sh, so this hook stays silent (or emits the loaded text) from
# the first turn.
SCRIPT_DIR="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MD_FILE="$SCRIPT_DIR/pre-message-gates.md"
LOADED_FILE="$SCRIPT_DIR/pre-message-gates-loaded.md"

# Guard against a TTY, and bound the read with timeout, so a manual or
# misbehaving invocation can never hang the hook.
if [ -t 0 ]; then
  RAW=""
else
  RAW="$(timeout 2 cat 2>/dev/null || true)"
fi

# Default to the full text; only PENDING=0 (below) switches to the loaded
# variant, and only once every check below succeeds.
PENDING=1
AGENT_ID=""
HAS_JQ=0
if command -v jq &>/dev/null; then
  HAS_JQ=1
fi

if [[ "$HAS_JQ" -eq 1 && -n "$RAW" ]]; then
  if JQ_OUT="$(printf '%s' "$RAW" | jq -sr '
    if length == 1 and (.[0] | type) == "object" then
      .[0] | [
        (if (.session_id | type) == "string" then (.session_id | sub("\n+$"; "") | if (contains("\n") | not) and test("^[A-Za-z0-9._-]+$") then . else "" end) else "" end),
        (if (.agent_id // null) != null and (.agent_id // null) != "" then "1" else "0" end)
      ] | join("\n")
    else
      error("not single object")
    end
  ' 2>/dev/null)"; then
    SESSION_ID="${JQ_OUT%%$'\n'*}"
    if [[ "${JQ_OUT#*$'\n'}" == "1" ]]; then
      AGENT_ID="1"
    fi
    if [[ -n "$SESSION_ID" && "$SESSION_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
      STATE_DIR="${BOOTSTRAP_GATE_STATE_DIR:-}"
      if [[ -z "$STATE_DIR" && -n "${CLAUDE_PROJECT_DIR:-}" ]]; then
        STATE_DIR="$CLAUDE_PROJECT_DIR/.claude"
      fi
      if [[ -n "$STATE_DIR" && -d "$STATE_DIR" ]]; then
        if [[ -f "$STATE_DIR/.bootstrap-pending-$SESSION_ID" ]]; then
          PENDING=1
        else
          PENDING=0
        fi
      fi
    fi
  fi
fi

TARGET_FILE="$MD_FILE"
if [[ "$PENDING" -eq 0 && -f "$LOADED_FILE" ]]; then
  TARGET_FILE="$LOADED_FILE"
fi

# update_prompt_count: counts one main-session prompt in
# $STATE_DIR/.prompt-count-$SESSION_ID and sets ADVISORY to the refresh line
# once the count reaches the threshold. A failed write leaves ADVISORY empty.
update_prompt_count() {
  # C locale: [0-9] must match ASCII digits only, not non-ASCII digits in a UTF-8 locale.
  local LC_ALL=C
  local count_file="$STATE_DIR/.prompt-count-$SESSION_ID"
  local count=0
  local count_text=""
  if [[ -f "$count_file" ]]; then
    count_text="$(head -c 32 -- "$count_file" 2>/dev/null | tr -d '\0' | head -n 1)"
    if [[ "$count_text" =~ ^[0-9]{1,9}$ ]]; then
      count=$((10#$count_text))
    fi
  fi
  local new_count=$((count + 1))
  local tmp_file="$count_file.tmp.$$"
  # A directory at the count path is a failed write: mv would move the tmp
  # file inside it instead of failing.
  if [[ ! -d "$count_file" ]] && { printf '%s\n' "$new_count" >"$tmp_file"; } 2>/dev/null && mv -f -- "$tmp_file" "$count_file" 2>/dev/null; then
    local threshold="${SKILL_REFRESH_PROMPT_THRESHOLD:-}"
    if [[ ! "$threshold" =~ ^[1-9][0-9]{0,8}$ ]]; then
      threshold=3
    fi
    if [[ "$new_count" -ge "$threshold" ]]; then
      ADVISORY="[SKILL-REFRESH: $new_count prompts since last skill load -- reload the skill for your active task before acting.]"
    fi
  else
    rm -f -- "$tmp_file" 2>/dev/null
  fi
}

# Count main-session prompts before the jq/python3 output check, so the count
# does not depend on python3. A subagent payload (agent_id set) is not counted.
ADVISORY=""
if [[ "$PENDING" -eq 0 && -z "$AGENT_ID" ]]; then
  update_prompt_count
fi

if [[ "$HAS_JQ" -eq 0 ]] && ! command -v python3 &>/dev/null; then
  printf '{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"[ERROR: python3 not found; hook content unavailable]"}}\n'
  exit 0
fi

if [[ ! -f "$MD_FILE" ]]; then
  printf '{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"[ERROR: pre-message-gates.md not found at %s]"}}\n' "$MD_FILE"
  exit 0
fi

# The loaded text is empty or whitespace only: inject nothing, unless the
# refresh advisory is due (then jq/python3 emits the advisory alone).
if [[ -z "$ADVISORY" && "$TARGET_FILE" == "$LOADED_FILE" && -r "$LOADED_FILE" ]] && ! grep -q '[^[:space:]]' "$LOADED_FILE"; then
  exit 0
fi

if [[ "$HAS_JQ" -eq 1 ]]; then
  jq -cn --rawfile c "$TARGET_FILE" --arg a "$ADVISORY" '{
    hookSpecificOutput: {
      hookEventName: "UserPromptSubmit",
      additionalContext: (
        if $a == "" then $c
        elif ($c | test("[^[:space:]]")) then
          (if ($c | endswith("\n")) then ($c + $a) else ($c + "\n" + $a) end)
        else $a
        end
      )
    }
  }'
else
  python3 - "$TARGET_FILE" "$ADVISORY" << 'PYEOF'
import json, pathlib, sys
content = pathlib.Path(sys.argv[1]).read_text()
advisory = sys.argv[2] if len(sys.argv) > 2 else ""
if advisory:
    if content.strip():
        if not content.endswith("\n"):
            content += "\n"
        content += advisory
    else:
        content = advisory
print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "UserPromptSubmit",
        "additionalContext": content
    }
}))
PYEOF
fi
