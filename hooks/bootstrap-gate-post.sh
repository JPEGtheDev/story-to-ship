#!/usr/bin/env bash
# PostToolUse hook (matcher Skill): bootstrap-gate-post.sh
#
# Every Skill call from the main session is recorded, one line per skill
# name, in .skills-loaded-<session_id>, deduplicated by exact line match.
# The same call also clears its name from .reload-pending-<session_id>, if one
# is pending (and deletes both .reload-pending-<session_id> and
# .reload-fresh-<session_id> when .reload-pending-<session_id> becomes empty):
#   Skill(session-bootstrap) also clears .bootstrap-pending-<session_id>, so
#     bootstrap-gate-pre.sh stops gating further tool calls in this session.
#   Skill(honesty) also clears .honesty-pending-<session_id>.
#   Skill(communication) also clears .communication-pending-<session_id>.
# Any other Skill name is still recorded and still clears its own pending
# entry, but maps to no flag file and is otherwise a no-op; any other tool
# is a no-op. A call from a subagent (a payload carrying agent_id) is a
# no-op before any state file is touched: only the main-thread session
# records skills or clears its own flags. Every main-session Skill call also
# deletes .prompt-count-<session_id>, restarting the per-session prompt count.
# Never blocks: always exits 0.
#
# Fail-open philosophy: this hook NEVER exits nonzero. Missing jq, malformed
# stdin, an unresolved state dir, an invalid session_id, or any other
# ambiguity all resolve to a plain exit 0 (state left untouched) rather than
# blocking or guessing. An invalid skill name still restarts the prompt count
# but changes no other state.
#
# State dir resolution: ${BOOTSTRAP_GATE_STATE_DIR:-$CLAUDE_PROJECT_DIR/.claude}.
# If neither variable is set, there is no safe place to read or write the
# flag files, the loaded-skills list, or the pending list, so this hook
# allows silently.
#
# Concurrency: updates to .skills-loaded-<session_id>,
# .reload-pending-<session_id>, and .reload-fresh-<session_id> are serialized per session under an advisory
# exclusive lock on $STATE_DIR/.reload-lock-<session_id> (never unlinked).
# Uses flock(1) when available, otherwise falls back to Python's
# fcntl.flock(LOCK_EX) around the entire read-modify-write, or to unlocked
# atomic temp-file replacement when neither flock nor python3 is present.

# Guard against a TTY, and bound the read with timeout, so a manual or
# misbehaving invocation can never hang the hook.
if [ -t 0 ]; then
  RAW=""
else
  RAW="$(timeout 2 cat 2>/dev/null || true)"
fi

command -v jq &>/dev/null || exit 0
[[ -z "$RAW" ]] && exit 0

AGENT_ID=""
TOOL_NAME=""
SKILL_NAME=""
SESSION_ID=""
{
  IFS= read -r -d '' AGENT_ID
  IFS= read -r -d '' TOOL_NAME
  IFS= read -r -d '' SKILL_NAME
  IFS= read -r -d '' SESSION_ID
} < <(printf '%s' "$RAW" | jq -s -j '
  def s: (. // "" | tostring | gsub("\u0000"; "?"));
  if length == 1 then
    .[0] | select(type == "object") |
    (.agent_id | s), "\u0000",
    (.tool_name | s), "\u0000",
    (if (.tool_input | type) == "object" then (.tool_input.skill | s) else "" end), "\u0000",
    (.session_id | s), "\u0000"
  else
    empty
  end
' 2>/dev/null)

# Subagents identify themselves via agent_id. A subagent's payload carries the
# main session's session_id, so without this check a subagent loading one of
# these skills would clear the main session's flag. Its calls are ignored,
# matching the exemption in bootstrap-gate-pre.sh.
if [[ -n "$AGENT_ID" ]]; then
  exit 0
fi

# The harness lists plugin skills as "<plugin>:<skill>". Strip everything
# through the last colon so each mapped skill matches with or without a
# plugin prefix -- e.g. both "honesty" and "<plugin>:honesty" map to the
# honesty flag below; a trailing colon such as "honesty:" strips to an
# empty name and matches nothing.
SKILL_NAME="${SKILL_NAME##*:}"

if [[ "$TOOL_NAME" != "Skill" ]]; then
  exit 0
fi

STATE_DIR="${BOOTSTRAP_GATE_STATE_DIR:-}"
if [[ -z "$STATE_DIR" ]]; then
  if [[ -n "${CLAUDE_PROJECT_DIR:-}" ]]; then
    STATE_DIR="$CLAUDE_PROJECT_DIR/.claude"
  else
    exit 0
  fi
fi

[[ -z "$SESSION_ID" ]] && exit 0

# A session_id outside this charset (e.g. containing "/") could
# traverse the state file paths below once concatenated. State can't be
# trusted for a hostile session_id, so fail open silently.
# Every path built from the id appends it after a fixed file-name prefix, so
# an id without "/" stays in the state dir.
[[ "$SESSION_ID" =~ ^[A-Za-z0-9._-]+$ ]] || exit 0

# Any main-session Skill call restarts the per-session prompt count, whatever
# the skill name. This runs before the name checks below, so it is not gated
# by them.
rm -f -- "$STATE_DIR/.prompt-count-$SESSION_ID" 2>/dev/null

update_skill_state() {
  if ! grep -qxF -- "$SKILL_NAME" "$LOADED_FILE" 2>/dev/null; then
    printf '%s\n' "$SKILL_NAME" >>"$LOADED_FILE" 2>/dev/null
  fi

  if [[ -f "$PENDING_FILE" ]]; then
    local tmp_file="$STATE_DIR/.reload-pending-$SESSION_ID.tmp.$$"
    grep -vxF -- "$SKILL_NAME" "$PENDING_FILE" >"$tmp_file" 2>/dev/null
    local grep_status=$?
    if [[ "$grep_status" -eq 0 ]]; then
      # Some lines remain (not every line matched): replace the pending
      # file with the filtered list.
      mv -f -- "$tmp_file" "$PENDING_FILE" 2>/dev/null || rm -f -- "$tmp_file" 2>/dev/null
    elif [[ "$grep_status" -eq 1 ]]; then
      # grep exits 1 with empty output when every line matched -- the
      # pending list is now empty, so drop the temp file, pending file,
      # and fresh marker rather than leaving an empty file behind.
      rm -f -- "$tmp_file" "$PENDING_FILE" "$FRESH_FILE" 2>/dev/null
    else
      # Any other status (e.g. 2: the pending file could not be read) is
      # an error, not "now empty" -- leave the pending file untouched and
      # only clean up the temp file, so an unreadable file never loses
      # its remaining names.
      rm -f -- "$tmp_file" 2>/dev/null
    fi
  fi
}

# Record the skill and clear its own pending entry only for a name in this
# same safe charset (an empty or malformed name -- e.g. a bare trailing
# colon, or a slash from an untrusted skill field -- is left unrecorded).
if [[ -n "$SKILL_NAME" && "$SKILL_NAME" =~ ^[A-Za-z0-9._-]+$ ]]; then
  LOADED_FILE="$STATE_DIR/.skills-loaded-$SESSION_ID"
  PENDING_FILE="$STATE_DIR/.reload-pending-$SESSION_ID"
  FRESH_FILE="$STATE_DIR/.reload-fresh-$SESSION_ID"
  LOCK_FILE="$STATE_DIR/.reload-lock-$SESSION_ID"

  if command -v flock &>/dev/null; then
    (
      flock -x 9 2>/dev/null || exit 0
      update_skill_state
    ) 2>/dev/null 9>>"$LOCK_FILE" || true
  elif command -v python3 &>/dev/null; then
    python3 - "$LOCK_FILE" "$LOADED_FILE" "$PENDING_FILE" "$SKILL_NAME" "$STATE_DIR/.reload-pending-$SESSION_ID.tmp.$$" "$FRESH_FILE" 2>/dev/null <<'PY' || true
import fcntl
import os
import sys

lock_file, loaded_file, pending_file, skill_name, tmp_file, fresh_file = sys.argv[1:7]
skill_b = skill_name.encode("utf-8")

try:
    lock_fd = os.open(lock_file, os.O_CREAT | os.O_WRONLY, 0o666)
except OSError:
    sys.exit(0)

try:
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
    except OSError:
        sys.exit(0)

    try:
        try:
            with open(loaded_file, "rb") as f:
                raw = f.read()
            lines = raw[:-1].split(b"\n") if raw.endswith(b"\n") else (raw.split(b"\n") if raw else [])
        except OSError:
            lines = []
        if skill_b not in lines:
            with open(loaded_file, "ab") as f:
                f.write(skill_b + b"\n")
    except OSError:
        pass

    if os.path.isfile(pending_file):
        try:
            with open(pending_file, "rb") as f:
                raw = f.read()
        except OSError:
            sys.exit(0)
        lines = raw[:-1].split(b"\n") if raw.endswith(b"\n") else (raw.split(b"\n") if raw else [])
        kept = [line for line in lines if line != skill_b]
        if kept:
            try:
                with open(tmp_file, "wb") as f:
                    f.write(b"\n".join(kept) + b"\n")
                os.replace(tmp_file, pending_file)
            except OSError:
                try:
                    os.unlink(tmp_file)
                except OSError:
                    pass
        else:
            for path in (pending_file, fresh_file):
                try:
                    os.unlink(path)
                except OSError:
                    pass
finally:
    os.close(lock_fd)
PY
  else
    update_skill_state
  fi
fi

# Map the loaded skill to the flag name it clears. Any skill not in this
# list is a no-op past this point.
case "$SKILL_NAME" in
  session-bootstrap) FLAG_NAME="bootstrap" ;;
  honesty) FLAG_NAME="honesty" ;;
  communication) FLAG_NAME="communication" ;;
  *) exit 0 ;;
esac

FLAG_FILE="$STATE_DIR/.$FLAG_NAME-pending-$SESSION_ID"
rm -f -- "$FLAG_FILE" 2>/dev/null

exit 0
