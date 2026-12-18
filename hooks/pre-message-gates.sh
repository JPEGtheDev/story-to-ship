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

if command -v jq &>/dev/null && [[ -n "$RAW" ]] && printf '%s' "$RAW" | jq empty 2>/dev/null; then
  SESSION_ID="$(printf '%s' "$RAW" | jq -r '.session_id // empty' 2>/dev/null)"
  AGENT_ID="$(printf '%s' "$RAW" | jq -r '.agent_id // empty' 2>/dev/null)"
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

TARGET_FILE="$MD_FILE"
if [[ "$PENDING" -eq 0 && -f "$LOADED_FILE" ]]; then
  TARGET_FILE="$LOADED_FILE"
fi

# Count main-session prompts before the python3 check, so the count does not
# depend on python3. A subagent payload (agent_id set) is not counted.
ADVISORY=""
if [[ "$PENDING" -eq 0 && -z "$AGENT_ID" ]]; then
  COUNT_FILE="$STATE_DIR/.prompt-count-$SESSION_ID"
  COUNT=0
  if [[ -f "$COUNT_FILE" ]]; then
    COUNT_TEXT="$(head -c 32 -- "$COUNT_FILE" 2>/dev/null | head -n 1)"
    if [[ "$COUNT_TEXT" =~ ^[0-9]{1,9}$ ]]; then
      COUNT=$((10#$COUNT_TEXT))
    fi
  fi
  NEW_COUNT=$((COUNT + 1))
  TMP_FILE="$COUNT_FILE.tmp.$$"
  # A directory at the count path is a failed write: mv would move the tmp
  # file inside it instead of failing.
  if [[ ! -d "$COUNT_FILE" ]] && printf '%s\n' "$NEW_COUNT" >"$TMP_FILE" 2>/dev/null && mv -f -- "$TMP_FILE" "$COUNT_FILE" 2>/dev/null; then
    THRESHOLD="${SKILL_REFRESH_PROMPT_THRESHOLD:-}"
    if [[ ! "$THRESHOLD" =~ ^[1-9][0-9]{0,8}$ ]]; then
      THRESHOLD=3
    fi
    if [[ "$NEW_COUNT" -ge "$THRESHOLD" ]]; then
      ADVISORY="[SKILL-REFRESH: $NEW_COUNT prompts since last skill load -- reload the skill for your active task before acting.]"
    fi
  else
    rm -f -- "$TMP_FILE" 2>/dev/null
  fi
fi

if ! command -v python3 &>/dev/null; then
  printf '{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"[ERROR: python3 not found; hook content unavailable]"}}\n'
  exit 0
fi

if [[ ! -f "$MD_FILE" ]]; then
  printf '{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"[ERROR: pre-message-gates.md not found at %s]"}}\n' "$MD_FILE"
  exit 0
fi

# The loaded text is empty or whitespace only: inject nothing, unless the
# refresh advisory is due (then python3 emits the advisory alone).
if [[ -z "$ADVISORY" && "$TARGET_FILE" == "$LOADED_FILE" && -r "$LOADED_FILE" ]] && ! grep -q '[^[:space:]]' "$LOADED_FILE"; then
  exit 0
fi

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
