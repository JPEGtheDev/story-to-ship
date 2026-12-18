#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MD_FILE="$SCRIPT_DIR/session-start.md"

# Read the SessionStart payload from stdin (Claude Code delivers {"source": ...} as JSON
# on stdin). Guard against a TTY, and bound the read with timeout, so a manual or
# misbehaving invocation can never hang the hook.
if [ -t 0 ]; then
  RAW=""
else
  RAW="$(timeout 2 cat 2>/dev/null || true)"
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
# A payload with a non-empty agent_id (read with jq -r '.agent_id // empty',
# the rule bootstrap-gate-pre.sh and bootstrap-gate-post.sh use) comes from a
# subagent (for example its own compaction) and carries the parent's
# session_id: for such a payload this whole block does nothing, on every
# source, so the parent's flags and reload list stay as they were.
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
#     hold tools until each pending name is re-invoked. Each role name holds
#     Edit, Write, NotebookEdit and Agent; each action name holds only its
#     own action (an agent dispatch, git commit or gh pr create, an edit
#     under skills/ or agents/).
# On source compact or resume: the pending set is the role skills (if any)
# followed by the five action skills, one name per line, no blanks, no
# duplicates. The roles are every line of the loaded list (load order)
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
# with no source field at all, both the loaded list and the pending file are
# deleted: a fresh session (startup/fork/clear/anything unrecognized) has no
# prior skill loads to reload, and stale state from a reused session_id must
# not carry over.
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

# fingerprint_field KEY prints the 16-hex SHA-256 prefix of the string field KEY of RAW,
# or nothing when the field is missing or not a string. One jq run reads the type and the
# value: a string is emitted behind an "s" marker, any other value emits no marker.
fingerprint_field() {
  local field_out field_value digest=""
  field_out="$(printf '%s' "$RAW" | jq -j --arg k "$1" 'if (.[$k] | type) == "string" then "s" + .[$k] else empty end' 2>/dev/null; printf x)"
  [[ "${field_out:0:1}" == "s" ]] || return 0
  field_value="${field_out:1}"
  field_value="${field_value%x}"
  if command -v sha256sum &>/dev/null; then
    digest="$(printf '%s' "$field_value" | sha256sum 2>/dev/null)"
  elif command -v shasum &>/dev/null; then
    digest="$(printf '%s' "$field_value" | shasum -a 256 2>/dev/null)"
  fi
  digest="${digest:0:16}"
  if [[ "$digest" =~ ^[0-9a-f]{16}$ ]]; then
    printf '%s' "$digest"
  fi
}

# Diagnostic capture (side effect only, fail-open): for every valid JSON object payload,
# append {"source":...,"keys":[...],"transcript_in_subagents":...,"cwd_in_worktrees":...}
# to .session-start-payload-log.jsonl in the state dir. source is null unless a string;
# keys are the sorted top-level key names only. The two booleans say whether
# transcript_path contains "/subagents/" and whether cwd contains "/.worktrees/": true or
# false for a string value, null otherwise. No path or cwd text is ever logged. Runs
# before the stamping block so it also covers payloads with agent_id or without session_id.
if command -v jq &>/dev/null && [[ -n "$RAW" ]] && printf '%s' "$RAW" | jq -e 'type == "object"' >/dev/null 2>&1; then
  if [[ -n "$BOOTSTRAP_STATE_DIR" ]] && mkdir -p "$BOOTSTRAP_STATE_DIR" 2>/dev/null; then
    printf '%s' "$RAW" | jq -c '
      {
        source: (if (.source | type) == "string" then .source else null end),
        keys: keys,
        transcript_in_subagents: (if (.transcript_path | type) == "string" then (.transcript_path | contains("/subagents/")) else null end),
        cwd_in_worktrees: (if (.cwd | type) == "string" then (.cwd | contains("/.worktrees/")) else null end)
      }' 2>/dev/null >>"$BOOTSTRAP_STATE_DIR/.session-start-payload-log.jsonl"
    # Fingerprint log (side effect only, fail-open): one line per payload appended to
    # .session-start-fingerprint-log.jsonl in the state dir: ts, source and the 16-hex
    # fingerprints from fingerprint_field (never raw values). SESSION_START_LOG_CLOCK is a
    # test-only ts override.
    FP_TS="${SESSION_START_LOG_CLOCK:-}"
    [[ -n "$FP_TS" ]] || FP_TS="$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null)"
    FP_SESSION_ID="$(fingerprint_field session_id)"
    FP_TRANSCRIPT_PATH="$(fingerprint_field transcript_path)"
    FP_PROMPT_ID="$(fingerprint_field prompt_id)"
    FP_LINE="$(printf '%s' "$RAW" | jq -c \
      --arg ts "$FP_TS" \
      --arg sid "$FP_SESSION_ID" \
      --arg tfp "$FP_TRANSCRIPT_PATH" \
      --arg pfp "$FP_PROMPT_ID" '
      {
        ts: $ts,
        source: (if (.source | type) == "string" then .source else null end),
        session_id_fp: (if $sid == "" then null else $sid end),
        transcript_path_fp: (if $tfp == "" then null else $tfp end),
        prompt_id_fp: (if $pfp == "" then null else $pfp end)
      }' 2>/dev/null)"
    if [[ -n "$FP_LINE" ]]; then
      { printf '%s\n' "$FP_LINE" >>"$BOOTSTRAP_STATE_DIR/.session-start-fingerprint-log.jsonl"; } 2>/dev/null
    fi
  fi
fi

if command -v jq &>/dev/null && [[ -n "$RAW" ]] && printf '%s' "$RAW" | jq empty 2>/dev/null; then
  BOOTSTRAP_SESSION_ID="$(printf '%s' "$RAW" | jq -r '.session_id // empty' 2>/dev/null)"
  # Non-empty agent_id means a subagent payload: skip the whole block below.
  BOOTSTRAP_AGENT_ID="$(printf '%s' "$RAW" | jq -r '.agent_id // empty' 2>/dev/null)"
  # A session_id outside this charset (e.g. containing "/") could
  # traverse the flag path outside the state dir once concatenated below;
  # skip stamping rather than trust it.
  # Every path built from the id appends it after a fixed file-name prefix, so
  # an id without "/" stays in the state dir.
  if [[ -z "$BOOTSTRAP_AGENT_ID" && -n "$BOOTSTRAP_SESSION_ID" && "$BOOTSTRAP_SESSION_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
    if [[ -n "$BOOTSTRAP_STATE_DIR" ]] && mkdir -p "$BOOTSTRAP_STATE_DIR" 2>/dev/null; then
      for BOOTSTRAP_FLAG_NAME in bootstrap honesty communication; do
        { : >"$BOOTSTRAP_STATE_DIR/.$BOOTSTRAP_FLAG_NAME-pending-$BOOTSTRAP_SESSION_ID"; } 2>/dev/null
      done
      # Every source resets the per-session prompt count (.prompt-count-<id>).
      rm -f -- "$BOOTSTRAP_STATE_DIR/.prompt-count-$BOOTSTRAP_SESSION_ID" 2>/dev/null

      BOOTSTRAP_SOURCE="$(printf '%s' "$RAW" | jq -r '.source // empty' 2>/dev/null)"
      RELOAD_LOADED_FILE="$BOOTSTRAP_STATE_DIR/.skills-loaded-$BOOTSTRAP_SESSION_ID"
      RELOAD_PENDING_FILE="$BOOTSTRAP_STATE_DIR/.reload-pending-$BOOTSTRAP_SESSION_ID"
      if [[ "$BOOTSTRAP_SOURCE" == "compact" || "$BOOTSTRAP_SOURCE" == "resume" ]]; then
        # Roles = every valid name in the loaded list (load order) that is in
        # the role list, one per line, no duplicates. A missing or unreadable
        # loaded list is skipped by the -r test below, so there are no roles
        # and the action names are still written.
        RELOAD_ROLES=""
        if [[ -r "$RELOAD_LOADED_FILE" ]]; then
          while IFS= read -r RELOAD_LINE || [[ -n "$RELOAD_LINE" ]]; do
            if [[ "$RELOAD_LINE" =~ ^[A-Za-z0-9._-]+$ ]]; then
              for RELOAD_ROLE_NAME in "${RELOAD_ROLE_NAMES[@]}"; do
                if [[ "$RELOAD_LINE" == "$RELOAD_ROLE_NAME" ]]; then
                  case $'\n'"$RELOAD_ROLES"$'\n' in
                    *$'\n'"$RELOAD_LINE"$'\n'*) ;;
                    *) RELOAD_ROLES+="${RELOAD_ROLES:+$'\n'}$RELOAD_LINE" ;;
                  esac
                  break
                fi
              done
            fi
          done <"$RELOAD_LOADED_FILE" 2>/dev/null
        fi
        RELOAD_SET="$RELOAD_ROLES"
        for RELOAD_ACTION_NAME in "${RELOAD_ACTION_NAMES[@]}"; do
          RELOAD_SET+="${RELOAD_SET:+$'\n'}$RELOAD_ACTION_NAME"
        done
        RELOAD_TMP_FILE="$BOOTSTRAP_STATE_DIR/.reload-pending-$BOOTSTRAP_SESSION_ID.tmp.$$"
        if { printf '%s\n' "$RELOAD_SET" >"$RELOAD_TMP_FILE"; } 2>/dev/null &&
          mv -f -- "$RELOAD_TMP_FILE" "$RELOAD_PENDING_FILE" 2>/dev/null; then
          RELOAD_PENDING_WRITTEN=1
          RELOAD_PENDING_ROLES="$RELOAD_ROLES"
        else
          rm -f -- "$RELOAD_TMP_FILE" "$RELOAD_PENDING_FILE" 2>/dev/null
        fi
      else
        rm -f -- "$RELOAD_LOADED_FILE" "$RELOAD_PENDING_FILE" 2>/dev/null
      fi
    fi
  fi
fi

if ! command -v python3 &>/dev/null; then
  printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"[ERROR: python3 not found; hook content unavailable]"}}\n'
  exit 0
fi

if [[ ! -f "$MD_FILE" ]]; then
  printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"[ERROR: session-start.md not found at %s]"}}\n' "$MD_FILE"
  exit 0
fi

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
            "verification-before-completion are re-invoked; an edit under "
            "skills/ or agents/ until writing-skills is re-invoked. Nothing else "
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
