#!/usr/bin/env bash
# PreToolUse hook (matcher Edit|Write): inline-edit-guard.sh
#
# Lets the main session edit a repository file itself, via the Edit or Write
# tool, only when the target is a prose file (by extension) and the change
# is small, both per file and cumulatively for the session. Anything larger,
# or any non-prose (code) file, is denied with a reason telling the
# coordinator to dispatch an implementer subagent instead -- an implementer
# edits code in its own worktree by design, so this hook never runs there.
#
# Fail-open list (disclosed, not silent): this hook allows the call
# (exit 0, empty stdout) rather than evaluating it when: jq is not on PATH;
# stdin is empty; stdin is not valid JSON; the payload carries a non-empty
# top-level agent_id (a dispatched subagent, never gated); tool_name is
# neither "Edit" nor "Write", or tool_input.file_path is empty; the state
# dir (${BOOTSTRAP_GATE_STATE_DIR:-$CLAUDE_PROJECT_DIR/.claude}) cannot be
# resolved (both unset/empty) or does not exist as a directory; session_id
# is empty or outside the ledger file-name charset (letters, digits, dot,
# underscore, hyphen); python3 is not on PATH; or the python scanner below
# hits any unexpected exception. Every other input is evaluated.
#
# Other exemptions, decided inside the python scanner: a path that resolves
# outside any git repository (including a path inside a repository's .git
# directory, where `git rev-parse --show-toplevel` fails); a path matched
# by that repository's .gitignore (via `git check-ignore`); the
# repository's own top-level plan.md specifically (a plan.md in a
# subdirectory is an ordinary file); and one Edit that adds the single
# line `.worktrees/` to the top-level .gitignore (no replace_all, no
# existing `.worktrees/` line, no carriage return in the file). Any other
# edit of a file named .gitignore, including a basename .gitignore in a
# subdirectory, is denied with the no-extension reason.
#
# What counts, and against what: the change is measured as a line diff
# (insertions plus deletions, via difflib.unified_diff with no context) of
# the edit -- old_string vs new_string for an Edit call (multiplied by the
# number of occurrences of old_string in the current file when replace_all
# is set), or the current on-disk file vs the new content for a Write call
# (a missing/unreadable file counts as empty, so every content line is an
# insertion). Two caps apply: INLINE_EDIT_MAX_LINES (default 10) changed
# lines per file, and INLINE_EDIT_SESSION_MAX (default 30) changed lines
# for the whole session, both tracked in a per-session ledger,
# <state dir>/.inline-edit-ledger-<session_id>.jsonl, appended to on every
# counted (allowed, non-exempt) edit. A denied edit is never appended. The
# ledger reader counts a row once when it repeats the previous row exactly
# (same path, lines and timestamp); see the residuals below. A
# third override, INLINE_EDIT_PROSE_EXTENSIONS (default "md txt", space
# separated, no leading dots, compared case-insensitively), controls which
# extensions are treated as prose; anything else is denied and pointed at
# an implementer. A cap value that is not a non-negative integer falls
# back to its default; an empty or whitespace-only extension list falls
# back to "md txt" (a non-empty list is used as given, without dots).
#
# Residuals (disclosed, not silent): the ledger is per session_id, so a
# coordinator that continues the same work across two separate sessions
# starts back at zero for both caps. NotebookEdit is not matched by this
# hook (only Edit and Write) and is never counted or gated here. Shell
# writes (redirects, cp, tee, an interpreter's own file-write calls, ...)
# are handled by hooks/shell-write-guard.sh, not this hook. An edit is
# counted the moment this hook allows it, before the tool itself runs, so
# a tool call that then fails or is rejected still spends budget.
# Concurrent Edit or Write calls in the same session serialize their
# ledger read, cap check, and atomic temp-file replacement via an advisory
# exclusive flock on <state dir>/.inline-edit-lock-<session_id>, avoiding
# lost updates, torn JSONL lines, and the read-before-write race on POSIX
# when the state dir is writable. On non-POSIX platforms lacking fcntl, or
# when the lockfile cannot be opened or locked (for example, a read-only
# state dir), the guard falls back to unlocked ledger reads and still
# enforces the caps. A changed line has no length limit: one long line
# counts as one line however many characters it holds. If the ledger
# replacement fails (for example, a temp file cannot be created in a
# read-only state dir), the OSError is ignored and the edit is allowed but
# not recorded: the running totals stop at what the ledger already holds,
# and with no ledger each edit is checked against the caps on its own size
# alone. The ledger is not protected from
# the main session (by default it sits in a gitignored path, which this
# hook exempts and the shell-write guard leaves alone), so deleting it
# from the shell, emptying or rewriting it (from the shell or with the
# Write or Edit tool), or making it unreadable lowers the running totals
# or resets them to zero.
# In a checkout where the guard is registered by both the plugin
# configuration (hooks/hooks.json) and the local configuration
# (.claude/settings.json), each edit normally runs two instances of this
# hook and writes its ledger row twice; the reader counts such a repeated
# row once. It skips a row only when the row is identical in path, lines
# and timestamp (one-second resolution) to the previous valid row (a valid
# row is one the reader's checks do not skip as blank, malformed, not a
# JSON object, or with a bad path or line count), so: (a) two separate
# edits of the same file with the same number of changed lines in the same
# second also count once; (b) repeated rows that are not next to each
# other, or whose timestamps fall in different seconds, still count twice;
# and (c) an instance that reads the ledger after the other instance has
# already written its row for the same edit counts that row, which no
# reader rule can remove. This also assumes the two instances run at about
# the same time.

# Guard against a TTY, and bound the read with timeout, so a manual or
# misbehaving invocation can never hang the hook. Mirrors
# bootstrap-gate-pre.sh and shell-write-guard.sh.
if [ -t 0 ]; then
  RAW=""
else
  RAW="$(timeout 2 cat 2>/dev/null || true)"
fi

# No jq, no gate: fail open.
command -v jq &>/dev/null || exit 0
[[ -z "$RAW" ]] && exit 0

# Single jq invocation validates JSON and extracts agent_id, tool_name,
# tool_input.file_path, and session_id safely (even when .tool_input is
# null or non-object).
JQ_FIELDS="$(printf '%s' "$RAW" | jq -sr '
  (if length == 1 and (.[0] | type) == "object" then .[0] else {} end) as $r |
  ($r.tool_input | if type == "object" then . else {} end) as $ti |
  def present(v):
    if v == null or v == false or v == "" then ""
    elif (v | type) == "string" and (v | gsub("\n"; "") == "") then ""
    else "1" end;
  [
    present($r.agent_id),
    (if $r.tool_name == "Edit" or $r.tool_name == "Write" then $r.tool_name else "" end),
    present($ti.file_path),
    ((if $r.session_id == null or $r.session_id == false then "" elif ($r.session_id | type) == "string" then $r.session_id else ($r.session_id | tostring) end) | gsub("[\u001f\r\n]"; "!"))
  ] | join("\u001f")
' 2>/dev/null)" || exit 0

IFS=$'\x1f' read -r HAS_AGENT_ID TOOL_NAME HAS_FILE_PATH SESSION_ID <<<"$JQ_FIELDS"

# Subagents identify themselves via agent_id; the gate never applies to
# them -- implementers edit code in their own worktrees by design.
if [[ -n "$HAS_AGENT_ID" ]]; then
  exit 0
fi

if [[ "$TOOL_NAME" != "Edit" && "$TOOL_NAME" != "Write" ]]; then
  exit 0
fi

[[ -z "$HAS_FILE_PATH" ]] && exit 0

STATE_DIR="${BOOTSTRAP_GATE_STATE_DIR:-}"
if [[ -z "$STATE_DIR" ]]; then
  if [[ -n "${CLAUDE_PROJECT_DIR:-}" ]]; then
    STATE_DIR="$CLAUDE_PROJECT_DIR/.claude"
  else
    exit 0
  fi
fi
[[ -d "$STATE_DIR" ]] || exit 0

[[ -z "$SESSION_ID" ]] && exit 0

# A session_id outside this charset could traverse the ledger path outside
# STATE_DIR once concatenated below. State can't be trusted for a hostile
# session_id, so fail open silently.
[[ "$SESSION_ID" =~ ^[A-Za-z0-9._-]+$ ]] || exit 0

# No python3, no scanner: fail open (disclosed above).
command -v python3 &>/dev/null || exit 0

# old_string, new_string, and content can be large or end in newlines that
# command substitution (and a bash variable holding them) would silently
# strip or that would blow past the ~128 KiB exec() argument/environment
# limit as an environment variable. Both would corrupt or bypass the line
# count below, so the python program reads and parses the raw payload
# itself (over a here-string, not an argument or an environment variable)
# for those three fields. tool_name, file_path, and replace_all are read
# from that same parsed payload too -- one source of truth -- rather than
# re-extracted into IEG_* variables; the TOOL_NAME and HAS_FILE_PATH read
# above exist only for this wrapper's own fail-open checks.
PROGRAM=$(cat <<'PY'
import difflib
import errno
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

try:
    import fcntl
except ImportError:
    fcntl = None


def nearest_existing_dir(path):
    """Walk up from path until an existing directory is found, so a
    lookup for a target under a not-yet-created directory (e.g.
    newdir/x.md) still runs from a real ancestor instead of failing on a
    missing directory."""
    d = path
    while d and not os.path.isdir(d):
        parent = os.path.dirname(d)
        if parent == d:
            return d
        d = parent
    return d


def parse_cap(raw, default):
    if raw and re.match(r'^[0-9]+$', raw):
        return int(raw)
    return default


def prose_extensions():
    raw = os.environ.get("IEG_PROSE_EXT_RAW", "").strip()
    if not raw:
        raw = "md txt"
    return raw.split()


def diff_count(old_lines, new_lines):
    count = 0
    for line in difflib.unified_diff(old_lines, new_lines, n=0, lineterm=""):
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+") or line.startswith("-"):
            count += 1
    return count


def read_lines(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return None


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def read_raw(path):
    # Keeps carriage returns (newline=""), so a CRLF file is visible as CRLF.
    try:
        with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
            return f.read()
    except OSError:
        return None


def is_worktrees_ignore_add(top, real, tool_name, tool_input):
    try:
        if tool_name != "Edit":
            return False
        if real != os.path.join(os.path.realpath(top), ".gitignore"):
            return False
        if tool_input.get("replace_all") is True:
            return False
        old_string = tool_input.get("old_string")
        new_string = tool_input.get("new_string")
        if not isinstance(old_string, str) or not isinstance(new_string, str):
            return False
        old = read_raw(real)
        if old is None or old_string == "" or old.count(old_string) != 1:
            return False
        if "\r" in old:
            return False
        new = old.replace(old_string, new_string, 1)
        old_body = old[:-1] if old.endswith("\n") else old
        new_body = new[:-1] if new.endswith("\n") else new
        old_lines = old_body.split("\n") if old_body else []
        if ".worktrees/" in old_lines:
            return False
        return new_body.split("\n") == old_lines + [".worktrees/"]
    except Exception:
        return False


def parse_ledger_bytes(raw_bytes, real):
    per_file = 0
    session = 0
    text = raw_bytes.decode("utf-8", errors="replace")
    previous = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        path = entry.get("path")
        n = entry.get("lines")
        if not isinstance(path, str) or isinstance(n, bool) or not isinstance(n, int):
            continue
        if n < 0:
            continue
        row = (path, n, entry.get("ts"))
        if row == previous:
            continue
        previous = row
        session += n
        if path == real:
            per_file += n
    return per_file, session


def read_ledger_bytes(ledger_path):
    try:
        with open(ledger_path, "rb") as f:
            return f.read(), True
    except OSError as e:
        if e.errno == errno.ENOENT:
            return b"", True
        return b"", False


def acquire_lock(lock_path):
    if fcntl is None:
        return None
    lock_fd = None
    try:
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        return lock_fd
    except OSError:
        if lock_fd is not None:
            try:
                os.close(lock_fd)
            except OSError:
                pass
        return None


def release_lock(lock_fd):
    if lock_fd is None:
        return
    if fcntl is not None:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
        except OSError:
            pass
    try:
        os.close(lock_fd)
    except OSError:
        pass


def write_ledger_atomic(state_dir, ledger_path, existing_bytes, entry):
    new_line = (json.dumps(entry) + "\n").encode("utf-8")
    if existing_bytes:
        sep = b"" if existing_bytes.endswith(b"\n") else b"\n"
        updated_bytes = existing_bytes + sep + new_line
    else:
        updated_bytes = new_line

    tmp_fd = None
    tmp_path = None
    try:
        tmp_fd, tmp_path = tempfile.mkstemp(dir=state_dir, prefix=".ieg-tmp-")
        tmp_file = os.fdopen(tmp_fd, "wb")
        tmp_fd = None
        try:
            tmp_file.write(updated_bytes)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        finally:
            tmp_file.close()
        os.replace(tmp_path, ledger_path)
        tmp_path = None
    except OSError:
        if tmp_fd is not None:
            try:
                os.close(tmp_fd)
            except OSError:
                pass
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def main():
    payload = json.load(sys.stdin)
    tool_input = payload.get("tool_input") or {}
    tool_name = payload.get("tool_name") or ""
    replace_all = tool_input.get("replace_all") is True

    file_path = tool_input.get("file_path") or ""
    real = os.path.realpath(file_path)

    lookup_dir = nearest_existing_dir(os.path.dirname(real))
    try:
        top_proc = subprocess.run(
            ["git", "-C", lookup_dir, "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=2,
        )
    except Exception:
        return
    if top_proc.returncode != 0:
        return
    top = top_proc.stdout.strip()

    try:
        ignore_proc = subprocess.run(
            ["git", "-C", top, "check-ignore", "-q", "--", real],
            capture_output=True, text=True, timeout=2,
        )
        if ignore_proc.returncode == 0:
            return
    except Exception:
        pass

    if real == os.path.join(top, "plan.md"):
        return

    if is_worktrees_ignore_add(top, real, tool_name, tool_input):
        return

    ext = os.path.splitext(real)[1]
    ext = ext[1:] if ext.startswith(".") else ext
    if os.path.basename(file_path) == ".gitignore":
        ext = ""
    extensions = prose_extensions()
    if ext.lower() not in [e.lower() for e in extensions]:
        ext_display = ext if ext else "(none)"
        allowed_list = ", ".join("." + e for e in extensions)
        print(
            "inline-edit guard: .%s files are dispatched to an implementer; "
            "only prose files (%s) may be edited inline" % (ext_display, allowed_list)
        )
        return

    if tool_name == "Write":
        content = tool_input.get("content") or ""
        old_lines = read_lines(real)
        if old_lines is None:
            old_lines = []
        new_lines = content.splitlines()
        n = diff_count(old_lines, new_lines)
    else:
        old_string = tool_input.get("old_string") or ""
        new_string = tool_input.get("new_string") or ""
        old_lines = old_string.splitlines()
        new_lines = new_string.splitlines()
        n = diff_count(old_lines, new_lines)
        if replace_all:
            text = read_text(real)
            occurrences = text.count(old_string) if text else 0
            multiplier = occurrences if occurrences > 0 else 1
            n = n * multiplier

    max_lines = parse_cap(os.environ.get("IEG_MAX_LINES_RAW", ""), 10)
    session_max = parse_cap(os.environ.get("IEG_SESSION_MAX_RAW", ""), 30)

    state_dir = os.environ.get("IEG_STATE_DIR", "")
    session_id = os.environ.get("IEG_SESSION_ID", "")
    ledger_path = os.path.join(state_dir, ".inline-edit-ledger-%s.jsonl" % session_id)
    lock_path = os.path.join(state_dir, ".inline-edit-lock-%s" % session_id)

    lock_fd = acquire_lock(lock_path)
    try:
        existing_bytes, ledger_readable = read_ledger_bytes(ledger_path)
        per_file, session = parse_ledger_bytes(existing_bytes, real)

        if n + per_file > max_lines:
            print(
                "inline-edit guard: %s would reach %d changed lines this "
                "session (cap %d); dispatch an implementer for this change"
                % (real, n + per_file, max_lines)
            )
            return
        if n + session > session_max:
            print(
                "inline-edit guard: inline edits this session would reach %d "
                "changed lines (cap %d); dispatch an implementer for this change"
                % (n + session, session_max)
            )
            return

        if ledger_readable:
            entry = {
                "path": real,
                "lines": n,
                "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            write_ledger_atomic(state_dir, ledger_path, existing_bytes, entry)
    finally:
        release_lock(lock_fd)


try:
    main()
except Exception:
    pass
PY
)

# $RAW is fed over a here-string (a redirection, not an exec argument or
# an environment variable), so its size is bounded only by memory, not by
# the ~128 KiB ARG_MAX that a large Write's content would otherwise hit.
REASON="$(
  IEG_STATE_DIR="$STATE_DIR" \
  IEG_SESSION_ID="$SESSION_ID" \
  IEG_MAX_LINES_RAW="${INLINE_EDIT_MAX_LINES:-}" \
  IEG_SESSION_MAX_RAW="${INLINE_EDIT_SESSION_MAX:-}" \
  IEG_PROSE_EXT_RAW="${INLINE_EDIT_PROSE_EXTENSIONS:-}" \
  python3 -c "$PROGRAM" <<<"$RAW"
)"

[[ -z "$REASON" ]] && exit 0

jq -cn \
  --arg reason "$REASON" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse", permissionDecision:"deny", permissionDecisionReason:$reason}}'

exit 0
