#!/usr/bin/env bash
# PreToolUse hook (matcher Bash): shell-write-guard.sh
#
# Denies a shell command that would overwrite an existing, git-tracked-or-
# untracked, non-ignored file, because a shell overwrite (a redirect, an
# in-place editor flag, cp/mv/install/rsync onto an existing destination,
# dd of=, or an interpreter snippet opening a path in write mode) bypasses
# the read-before-write guarantee that the Edit and Write tools provide --
# those tools require the file to have been Read first in this session;
# a raw shell write has no such check.
#
# Fail-open list (disclosed, not silent): this hook allows the call
# (exit 0, empty stdout) rather than evaluating it when: jq is not on
# PATH; python3 is not on PATH; stdin is empty; stdin is not valid JSON;
# tool_name is not "Bash"; tool_input.command is empty or missing. Every
# other input is evaluated.
#
# Two rules, keyed on the payload's top-level agent_id (empty for the main
# thread, non-empty inside a dispatched subagent):
#
# Overwrite protection applies to every caller, main thread or subagent
# alike. Unlike bootstrap-gate-pre.sh and workflow-model-guard.sh (both of
# which skip any call carrying a top-level agent_id), this guard does not
# exempt subagents from the overwrite rule -- an implementer's
# `cat > some/tracked/file` is the same defect as the coordinator's own
# session doing it. See hooks/README.md.
#
# For the main thread only (no top-level agent_id), this guard also denies
# new files, and appends (`>>`, `tee -a`/`--append`, an interpreter open()
# in "a" or "x" mode -- writeFileSync is covered by the new-file clause,
# not by a mode), on any repository path that is not gitignored. This
# closes the common shell routes around the inline-edit guard hook, which
# counts the coordinator's Edit and Write changes; it does not close every
# route (see the residuals below). A dispatched subagent
# keeps today's behavior for these shapes exactly (new files, appends,
# and exclusive-create opens are allowed for it). The /tmp/ and /dev/ variable
# check under "Variable rule" below is an exception and applies to every caller.
#
# One shape is allowed on the main thread: a command that is a single
# top-level segment, `echo` or `printf` whose only payload is the literal
# `.worktrees/` (quoted or bare), appended with `>>` to the top-level
# .gitignore (is_gitignore_worktrees_append). The allowed shape is top-level
# only: a subshell `( )`, a command substitution `$( )` or backticks, and a
# `bash -c` or `eval` body are denied even when they hold the same append.
# Every other shape is also denied, including a command with any other
# segment (after `;`, `&&`, `||`, `|`, `&`, or a newline), `>` or `>|` onto
# that file, a different payload, a nested .gitignore, and any other target.
# No other escape hatch exists: there is no env var, no inline comment, and
# no config option that lifts this guard for a specific command. The sanctioned
# route to overwrite a protected file is the Edit or Write tool (Read the
# file first, then Edit or Write it).
#
# Residual (disclosed, not silent -- see the python scanner below for the
# exhaustive candidate-target rule list): git checkout/restore onto a
# tracked file, formatters invoked with an in-place flag this scanner does
# not recognize, other interpreters, `source`/`bash file.sh` executing a
# script that itself writes, `cp -r` recursing onto a directory of existing
# files, language-level file-write APIs this scanner does not pattern-match
# (e.g. pathlib's Path().write_text in Python), and shell functions/aliases
# that wrap a write are none of them checked -- they fall through as allow.
# If git is not on PATH or a git call times out, the candidate target is
# denied (the guard fails closed on those two errors, unlike the jq/python3
# fail-open cases). A nonzero exit from the repository lookup (git
# rev-parse) means "not a repository" and the write is allowed; once the
# target is known to be inside a repository, only a successful git
# check-ignore match frees it, and any other check-ignore result or error
# leaves it protected. For the main thread, the scanner denies only the
# write mechanisms it recognizes -- confirmed to get through: `touch`,
# `ln -s` to a new link, `curl -o` and other download-to-file tools, node
# `fs.appendFileSync` / `fs.openSync(..., 'a')`, and some `>&` words. bash
# takes a `>&` word as the redirect target. A literal word without `$` is
# checked like `>`, and so is a `<>` target. Any other `>&` word is still read
# as a command word, and the command is judged a second time without it, so
# the word cannot hide the command. When the two judgements end in different
# directories, the directory is unknown from then on. The word itself is
# checked as a target only when the command sets all its variables to plain
# text, and then like the same path typed literally. So `echo x >&$PWD/f` and a
# glob word after `echo` are not checked, for every caller. One exception: a
# relative path is not checked after a `cd`, `pushd` or `popd` the guard cannot
# follow. Commands
# the scanner does not model get past both rules, for every caller:
# `git apply`, `git am`, and `patch`; the in-place editors `ed`,
# `vim -es`, `awk -i inplace`, and `sponge`; and a script file run by an
# interpreter (`python3 script.py`, `node script.js`).
#
# Variable rule: a redirect target that uses a shell variable is allowed when
# the same command sets it to a plain value and the resolved path lies outside
# every git repository. Plain means literal or quoted text with no expansion,
# glob character, `^`, `#`, `<`, `>`, parenthesis or pipe, and no leading or
# trailing blank. The rule covers redirect targets only and applies only after
# a command it lists; other forms keep their earlier verdict.
# Exception: a checked target that starts with a literal /tmp/ or /dev/ and
# uses $NAME or ${NAME} is judged with the plain values written into it, and
# is denied when that leads into a repository. It applies to every caller and
# also denies git-ignored files and a subagent's new files inside a repository,
# except a `>&` word.
# This is a narrow extra check, not a complete one. A value is plain when it is
# set as NAME=value, in double quotes, single quotes or bare, and holds no $,
# backtick or backslash. NAME=value text in an argument (`make NAME=value`), a
# comment, a heredoc body or quoted text counts too when a blank, `;`, `&`, `|`,
# `)` or the end follows it, and the last one is used. The path check is the one
# used above, so it also refuses /proc and hard-linked files. Not judged: a
# resulting /dev/ path without "..", a value from $( ) or backticks, the part a
# += appends, a loop variable, a name written right after `=`, a bare empty value
# (`S=`), a value only partly quoted (`D="x"/y`), a name set outside the command
# or as `export "NAME=value"`, a zsh flag or array element, a ".." after a symlink
# (resolved as text, as for a path typed literally), a later word of an unquoted
# value with a space when that word is a relative path, except in a `>&` word
# (the value is still judged as one path, and so are its first word and any
# absolute later word), and the directory given with -t or --target-directory
# when it is double-quoted or no source is a literal path.
# A single-quoted $NAME beside an unquoted one is written into as well.

# Guard against a TTY, and bound the read with timeout, so a manual or
# misbehaving invocation can never hang the hook. Mirrors
# workflow-model-guard.sh.
if [ -t 0 ]; then
  RAW=""
else
  RAW="$(timeout 2 cat 2>/dev/null || true)"
fi

# No jq, no gate: fail open.
command -v jq &>/dev/null || exit 0
[[ -z "$RAW" ]] && exit 0

# Single jq invocation validates JSON and extracts tool_name,
# tool_input.command, cwd, and agent_id as NUL-delimited fields so embedded
# newlines, tabs, quotes, and backslashes pass through intact.
TOOL=""
CMD=""
CWD=""
AGENT_ID=""
JQ_OK=""
{
  IFS= read -r -d '' TOOL
  IFS= read -r -d '' CMD
  IFS= read -r -d '' CWD
  IFS= read -r -d '' AGENT_ID
  IFS= read -r -d '' JQ_OK
} < <(printf '%s' "$RAW" | jq -s -j '
  def s: (. // "" | tostring | gsub("\u0000"; ""));
  if length == 1 then
    .[0] | select(type == "object") |
    (.tool_name | s), "\u0000",
    (if (.tool_input | type) == "object" then (.tool_input.command | s) else "" end), "\u0000",
    (.cwd | s), "\u0000",
    (.agent_id | s), "\u0000",
    "1\u0000"
  else
    empty
  end
' 2>/dev/null)

[[ "$JQ_OK" == "1" ]] || exit 0
[[ "$TOOL" == "Bash" ]] || exit 0
[[ -z "$CMD" ]] && exit 0
[[ -z "$CWD" ]] && CWD="$PWD"

# Subagents identify themselves via agent_id; the main-thread-only rules
# below apply only when this is empty.
if [[ -n "$AGENT_ID" ]]; then
  SWG_MAIN_THREAD=0
else
  SWG_MAIN_THREAD=1
fi

# No python3, no scanner: fail open (disclosed above).
command -v python3 &>/dev/null || exit 0

REASON="$(SWG_COMMAND="$CMD" SWG_CWD="$CWD" SWG_MAIN_THREAD="$SWG_MAIN_THREAD" python3 -S -I - <<'PY'
import os
import re
import subprocess


class ParseError(Exception):
    """A command could not be tokenized safely."""


class DenyFound(Exception):
    """Short-circuit control flow: a deny verdict was reached."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


PREFIX_WORDS = {
    "sudo", "env", "command", "exec", "nohup", "nice", "time", "builtin",
}

NESTED_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
INTERPRETERS = {"python", "python2", "python3", "node", "nodejs"}

# Read once into a module-level constant: SWG_MAIN_THREAD="1" means the hook
# payload carried no top-level agent_id (a main-thread call); "0" (or
# anything else) means a dispatched subagent. See the header comment above
# for the two rules this flag switches between.
MAIN_THREAD = os.environ.get("SWG_MAIN_THREAD", "0") == "1"

# Redirect operator texts. Each operator stands before any shorter operator
# that is its prefix, so "<<<" matches before "<<" and "<<" before "<".
# Which of them write is decided by WRITE_REDIRECT_OPS and MAIN_THREAD_APPEND_OPS.
# '&>' and '&>>' are not listed: tokenize_and_scan reads them at the '&', so a
# digit before them stays an ordinary word.
REDIRECT_OPS = [
    "<<<", "<<-",
    "<<", ">>", ">|", "<>", ">&", "<(", ">(",
    ">", "<&", "<",
]

# Redirect operators whose target word is a write destination, checked on
# every segment. '>>' and '&>>' are write destinations only on the main
# thread, where an append counts as a write.
WRITE_REDIRECT_OPS = {">", ">|", ">&", "<>", "&>", "&>|"}
MAIN_THREAD_APPEND_OPS = {">>", "&>>", "&>>|"}

# A word of this form touching a redirect operator (no space between) is that
# redirect's named descriptor ({fd}>file), not a command word.
NAMED_FD_RE = re.compile(r'^\{[A-Za-z_][A-Za-z0-9_]*\}$')

# Operators that consume their following word as the redirect target (the
# word is removed from the command words). Heredocs (<<, <<-) and the
# fused fd forms (>&N, >&-, <&N, <&-) consume nothing. A '>&' word that is
# literal and has no '$' is consumed. Any other '>&' word is read twice: first
# as a command word, then as the target (see tokenize_and_scan).
REDIRECT_CONSUMES = {
    "<", "<&", "<<<", "<>", ">", ">>", ">|", "&>", "&>>", ">&",
}

# Characters that terminate a bare (unquoted) heredoc delimiter word. Shared
# by parse_heredoc_delimiter so the top-level tokenizer and the nested
# paren/backtick span-matchers agree on exactly one word-terminator set.
HEREDOC_DELIM_TERMINATORS = " \t\n<>;&|()"


def parse_heredoc_delimiter(s, i):
    """s[i] is the position immediately after a matched '<<'/'<<-'
    operator. Skips leading spaces/tabs, then reads the whole heredoc
    delimiter word and removes its quotes and backslashes, as bash does to
    find the terminator line. Returns (delim_text, index_after_delim)."""
    n = len(s)
    while i < n and s[i] in (" ", "\t"):
        i += 1
    parts = []
    while i < n and s[i] not in HEREDOC_DELIM_TERMINATORS:
        c = s[i]
        if s[i:i + 2] in ("$'", '$"'):
            # bash decodes escapes inside $'...'; this scanner does not.
            if c + s[i + 1] == "$'" and "\\" in s[i + 2:s.find("'", i + 2)]:
                raise ParseError("escape in a $'...' heredoc delimiter")
            i += 1
            continue
        if c in ("'", '"'):
            j = i + 1
            while j < n and s[j] != c:
                j += 2 if c == '"' and s[j] == "\\" else 1
            if j >= n:
                raise ParseError("unterminated %s quote" %
                                 ("single" if c == "'" else "double"))
            body = s[i + 1:j]
            if c == '"':
                body = re.sub(r'\\([$`"\\])', r'\1', body)
            parts.append(body)
            i = j + 1
            continue
        if c == "\\":
            parts.append(s[i + 1:i + 2])
            i = min(i + 2, n)
            continue
        parts.append(c)
        i += 1
    return "".join(parts), i


def consume_heredoc_body(s, i, delim, strip_tabs, collect):
    """s[i] is the position right after the newline that starts heredoc
    body consumption. Reads lines until one equals delim (after stripping
    leading tabs if strip_tabs), raising ParseError("unterminated heredoc")
    if the delimiter is never found before the end of the text. Returns
    (index_after_delim_line, body_or_None) -- body is the consumed lines
    joined with a trailing newline when collect is True (the shape
    tokenize_and_scan stores on segment.heredoc_bodies for the interpreter
    rule), or None when collect is False (find_matching_paren and
    find_matching_backtick only need to skip past the body to keep their
    own quote/paren-depth tracking correct, not its text)."""
    n = len(s)
    body_lines = [] if collect else None
    while i <= n:
        nl = s.find("\n", i)
        line_end = nl if nl != -1 else n
        line = s[i:line_end]
        cmp_line = line.lstrip("\t") if strip_tabs else line
        if cmp_line == delim:
            i = line_end + 1 if nl != -1 else n
            if collect:
                return i, "\n".join(body_lines) + ("\n" if body_lines else "")
            return i, None
        if collect:
            body_lines.append(line)
        if nl == -1:
            raise ParseError("unterminated heredoc")
        i = nl + 1
    raise ParseError("unterminated heredoc")


def _scan_nested_span(s, open_idx, closer):
    """Shared quote- and heredoc-aware walk used by find_matching_paren
    (closer is a depth-counted ')') and find_matching_backtick (closer is
    an unescaped '`', which does not nest via depth -- a literal nested
    backtick must itself be backslash-escaped in real bash). Returns
    (inner_text, index_after_close)."""
    n = len(s)
    i = open_idx + 1
    start = i
    state = "normal"
    pending_heredocs = []
    depth = 1
    while i < n:
        c = s[i]
        if state == "squote":
            if c == "'":
                state = "normal"
            i += 1
            continue
        if state == "dquote":
            if c == "\\":
                i += 2
                continue
            if c == '"':
                state = "normal"
            i += 1
            continue

        # state == "normal"
        if c == "\n":
            if pending_heredocs:
                i += 1
                for delim, strip_tabs in pending_heredocs:
                    i, _ = consume_heredoc_body(s, i, delim, strip_tabs, False)
                pending_heredocs = []
                continue
            i += 1
            continue
        if c == "\\":
            i += 2
            continue
        if c == "'":
            state = "squote"
            i += 1
            continue
        if c == '"':
            state = "dquote"
            i += 1
            continue
        if closer == ")":
            if c == "(":
                depth += 1
                i += 1
                continue
            if c == ")":
                depth -= 1
                if depth == 0:
                    return s[start:i], i + 1
                i += 1
                continue
        elif c == "`":
            return s[start:i], i + 1
        if s[i:i + 3] == "<<<":
            i += 3
            continue
        if s[i:i + 3] == "<<-" or s[i:i + 2] == "<<":
            strip_tabs = s[i:i + 3] == "<<-"
            i += 3 if strip_tabs else 2
            delim, i = parse_heredoc_delimiter(s, i)
            pending_heredocs.append((delim, strip_tabs))
            continue
        i += 1
    if pending_heredocs:
        raise ParseError("unterminated heredoc")
    if state == "squote":
        raise ParseError("unterminated single quote")
    if state == "dquote":
        raise ParseError("unterminated double quote")
    raise ParseError("unterminated parenthesis" if closer == ")" else "unterminated backtick")


def find_matching_paren(s, open_idx):
    """s[open_idx] == '('. Return (inner_text, index_after_close).

    Quote-aware AND heredoc-aware: a `<<`/`<<-` inside the span queues a
    heredoc whose body (consumed at the next unescaped newline, exactly as
    at top level) is skipped without letting its content perturb the
    quote-depth tracking used to find the matching close paren.
    """
    return _scan_nested_span(s, open_idx, ")")


def find_matching_backtick(s, open_idx):
    """s[open_idx] == '`'. Return (inner_text, index_after_close).

    Quote-aware and heredoc-aware, mirroring find_matching_paren, but
    delimited by an unescaped closing backtick rather than paren depth --
    bash backtick substitution does not nest via bare backticks.
    """
    return _scan_nested_span(s, open_idx, "`")


def match_redirect(s, i):
    """Try to match a redirect operator at position i (not inside quotes).

    Returns (op_text, end_index, digit_prefix) or None. digit_prefix is the
    leading fd-number text ("" if none).
    """
    n = len(s)
    j = i
    while j < n and s[j].isdigit():
        j += 1
    digit_prefix = s[i:j]
    rest = s[j:]

    if rest.startswith(">") and i > 0 and s[i - 1] == "-" and not digit_prefix:
        # the `->` arrow case: not a redirect.
        return None

    # fd-dup / fd-close forms (>&N, >&-, <&N, <&-) and the fd-move forms
    # (>&N-, <&N-) consume the whole thing and are never a candidate. A
    # numbered form is fused only at a word boundary: '>&2x' is a redirect to
    # a file named 2x, not a fused form. A close (>&-, <&-) ends at the dash,
    # so a word glued to it is a separate word.
    m = re.match(r'^[<>]&(\d+-?|-)', rest)
    if m and (m.group(1) == "-" or j + m.end() >= n or
              s[j + m.end()] in HEREDOC_DELIM_TERMINATORS):
        return (digit_prefix + m.group(0), j + m.end(), digit_prefix)

    for op in REDIRECT_OPS:
        if rest.startswith(op):
            if op in ("<", "<(", "<<", "<<-", "<<<", "<>") and not digit_prefix:
                return (op, j + len(op), digit_prefix)
            if op in ("<", "<(", "<<", "<<-", "<<<", "<>") and digit_prefix:
                return (digit_prefix + op, j + len(op), digit_prefix)
            if op == ">" and i > 0 and s[i - 1] == "-" and not digit_prefix:
                continue
            return (digit_prefix + op, j + len(op), digit_prefix)
    return None


class Token(object):
    # literal: False when the word holds a glob, command substitution or
    # double-quoted "$". unquoted_dollar: True when the word holds an
    # unquoted, unescaped "$" (a variable reference the scanner cannot expand).
    # An unquoted_dollar token is still literal-checked after the dollar rule.
    __slots__ = ("text", "literal", "unquoted_dollar")

    def __init__(self, text="", literal=True, unquoted_dollar=False):
        self.text = text
        self.literal = literal
        self.unquoted_dollar = unquoted_dollar


class Segment(object):
    def __init__(self):
        self.tokens = []          # list of ("word", Token) or ("op", str)
        self.targets = set()      # indexes into tokens of redirect-target words
        self.heredoc_bodies = []
        self.dup_words = set()    # ">&" words judged twice: as command, then as target


def logical_chars(text, i, limit=None):
    """Read from text[i] to the next newline (or limit characters) with
    continuations removed. Returns (chars, ends), where ends[k] is the index
    in text just after chars[k]."""
    n = len(text)
    chars = []
    ends = []
    while i < n and text[i] != "\n" and (limit is None or len(chars) < limit):
        if text[i] == "\\" and i + 1 < n:
            if text[i + 1] != "\n":
                chars.extend(text[i:i + 2])
                ends.extend((i + 1, i + 2))
            i += 2
            continue
        chars.append(text[i])
        i += 1
        ends.append(i)
    return "".join(chars), ends


def join_heredoc_body(text, i, delim, strip_tabs, literal, out):
    """Copy one heredoc body and its terminator line to out, starting at
    text[i]. A literal body is copied line by line; otherwise a line ending
    in an odd number of backslashes is joined to the next before it is
    compared with delim. Returns the index after the terminator line."""
    n = len(text)
    parts = []
    while True:
        nl = text.find("\n", i)
        end = nl if nl != -1 else n
        piece = text[i:end]
        i = end + 1 if nl != -1 else n
        if not literal and nl != -1 and (len(piece) - len(piece.rstrip("\\"))) % 2:
            parts.append(piece[:-1])
            continue
        parts.append(piece)
        line = "".join(parts)
        parts = []
        out.append(line)
        if nl != -1:
            out.append("\n")
        if nl == -1 or (line.lstrip("\t") if strip_tabs else line) == delim:
            return i


def join_continuations(text):
    """Remove every backslash-newline pair that bash would treat as a line
    continuation: those outside single quotes (inside double quotes too) and
    outside the body of a quoted-delimiter heredoc. Inside backticks bash
    joins such a body too. Quote marks in any heredoc body are plain text.
    Any other backslash pair is copied unchanged so its second character is
    never read as a quote."""
    out = []
    n = len(text)
    i = 0
    quote = ""
    # One frame per open '(' or backtick, as the span matchers nest them:
    # (closer, pending heredocs, inside backticks, quote state to restore).
    frames = [("", [], False, "")]
    while i < n:
        c = text[i]
        closer, pending, in_backticks, outer_quote = frames[-1]
        if quote == "'":
            if c == "'":
                quote = ""
            out.append(c)
            i += 1
            continue
        if c == "\\":
            if i + 1 < n:
                if text[i + 1] != "\n":
                    out.append(text[i:i + 2])
                i += 2
                continue
            out.append(c)
            i += 1
            continue
        if c == "`":
            if closer == "`" and not quote:
                frames.pop()
                quote = outer_quote
            else:
                frames.append(("`", [], True, quote))
                quote = ""
        elif quote == '"':
            if c == '"':
                quote = ""
            elif c == "$":
                head, ends = logical_chars(text, i, 2)
                if head == "$(":
                    frames.append((")", [], in_backticks, quote))
                    quote = ""
                    out.append(head)
                    i = ends[1]
                    continue
        elif c in ("'", '"'):
            quote = c
        elif c == "(":
            frames.append((")", [], in_backticks, ""))
        elif c == ")" and closer == ")":
            frames.pop()
            quote = outer_quote
        elif c == "\n":
            out.append(c)
            i += 1
            for delim, strip_tabs, literal in pending:
                i = join_heredoc_body(text, i, delim, strip_tabs, literal, out)
            del pending[:]
            continue
        elif c == "<":
            head, ends = logical_chars(text, i, 3)
            if head == "<<<":
                out.append(head)
                i = ends[2]
                continue
            if head.startswith("<<"):
                line, ends = logical_chars(text, i)
                op_len = 3 if line.startswith("<<-") else 2
                delim, end = parse_heredoc_delimiter(line, op_len)
                quoted = any(q in line[op_len:end] for q in "'\"\\")
                pending.append((delim, op_len == 3, quoted and not in_backticks))
                out.append(line[:end])
                i = ends[end - 1]
                continue
        out.append(c)
        i += 1
    return "".join(out)


def tokenize_and_scan(text, base, top_cwd, nested=False):
    """Recursive-descent scan of one chunk of shell text.

    Returns None (allow) or raises DenyFound with the first denial found,
    scanning in segment (i.e. left-to-right, top-to-bottom) order. Also
    may raise ParseError for an unterminated construct. nested is True for
    every recursive scan (subshell, command substitution, bash -c or eval
    body); the single-segment allowance applies only at depth 0.
    """
    text = join_continuations(text)
    n = len(text)
    i = 0
    segments = []
    seg = Segment()
    cur = None  # current Token being built, or None
    pending_heredocs = []  # list of (delim_text, strip_tabs)
    # Operator base (e.g. ">", ">&") whose next word is its redirect target,
    # or None. Reset at every segment boundary.
    want_target = None

    def flush_word():
        nonlocal cur, want_target
        if cur is not None:
            idx = len(seg.tokens)
            seg.tokens.append(("word", cur))
            if want_target is not None:
                # A literal '>&' word with no '$' is the target. Any other
                # '>&' word goes in dup_words: the segment is judged first
                # with it as a command word, then with it as the target.
                if want_target != ">&" or (cur.literal and "$" not in cur.text):
                    seg.targets.add(idx)
                else:
                    seg.dup_words.add(idx)
                want_target = None
            cur = None

    def start_word():
        nonlocal cur
        if cur is None:
            cur = Token("", True)
        return cur

    def finalize_segment():
        nonlocal seg, want_target
        flush_word()
        want_target = None
        if seg.tokens:
            segments.append(seg)
        seg = Segment()

    while i < n:
        c = text[i]

        if c == "\\":
            # Backslash-escape: consumes the next character literally.
            if i + 1 >= n:
                start_word()
                i += 1
                continue
            nxt = text[i + 1]
            if nxt == "\n":
                # Unquoted backslash-newline is a line continuation: it adds
                # nothing to any word.
                i += 2
                continue
            start_word().text += nxt
            i += 2
            continue

        if c == "'":
            start_word()
            j = text.find("'", i + 1)
            if j == -1:
                raise ParseError("unterminated single quote")
            cur.text += text[i + 1:j]
            i = j + 1
            continue

        if c == '"':
            start_word()
            j = i + 1
            buf = []
            closed = False
            while j < n:
                cj = text[j]
                if cj == "\\" and j + 1 < n and text[j + 1] in ('"', "\\", "$", "`", "\n"):
                    buf.append(text[j + 1])
                    j += 2
                    continue
                if cj == "$" and j + 1 < n and text[j + 1] == "(":
                    # $( ) inside a double-quoted string: bash resets
                    # quoting context to normal for the substitution's own
                    # span, so it must be located with the same quote- and
                    # heredoc-aware matcher used outside quotes, and its
                    # contents recursively scanned for a hidden write --
                    # not just copied through as opaque text.
                    cur.literal = False
                    inner, end2 = find_matching_paren(text, j + 1)
                    tokenize_and_scan(inner, base, top_cwd, nested=True)
                    buf.append(text[j:end2])
                    j = end2
                    continue
                if cj == "`":
                    # Backtick substitution inside a double-quoted string:
                    # same recursion as $( ), delimited by an unescaped
                    # backtick instead of a matching close paren.
                    cur.literal = False
                    inner, end2 = find_matching_backtick(text, j)
                    tokenize_and_scan(inner, base, top_cwd, nested=True)
                    buf.append(text[j:end2])
                    j = end2
                    continue
                if cj == '"':
                    closed = True
                    j += 1
                    break
                if cj == "$":
                    cur.literal = False
                buf.append(cj)
                j += 1
            if not closed:
                raise ParseError("unterminated double quote")
            cur.text += "".join(buf)
            i = j
            continue

        if c in (" ", "\t"):
            flush_word()
            i += 1
            continue

        if c == "\n":
            if pending_heredocs:
                i += 1
                for delim, strip_tabs in pending_heredocs:
                    i, body = consume_heredoc_body(text, i, delim, strip_tabs, True)
                    seg.heredoc_bodies.append(body)
                pending_heredocs = []
                # The newline ends the command, unless the line ended in an
                # operator: then the segment is still empty and keeps the
                # bodies for the command on the next line.
                flush_word()
                if seg.tokens:
                    finalize_segment()
                continue
            flush_word()
            finalize_segment()
            i += 1
            continue

        if c == ";":
            flush_word()
            finalize_segment()
            i += 1
            continue

        if c == "&":
            if text[i:i + 2] == "&&":
                flush_word()
                finalize_segment()
                i += 2
                continue
            # '&>', '&>>', '&>|' and '&>>|' are redirect operators, not a
            # background separator: they never split the segment.
            if text[i:i + 2] == "&>":
                flush_word()
                if text[i:i + 4] == "&>>|":
                    op_text = "&>>|"
                elif text[i:i + 3] == "&>|":
                    op_text = "&>|"
                elif text[i:i + 3] == "&>>":
                    op_text = "&>>"
                else:
                    op_text = "&>"
                seg.tokens.append(("op", op_text))
                want_target = op_text
                i += len(op_text)
                continue
            # bare & (background) -- '&>' and '&>>' were handled just above.
            # A raw '&' reaching this point is a background/separator token.
            flush_word()
            finalize_segment()
            i += 1
            continue

        if c == "|":
            if text[i:i + 2] == "|&":
                flush_word()
                finalize_segment()
                i += 2
                continue
            if text[i:i + 2] == "||":
                flush_word()
                finalize_segment()
                i += 2
                continue
            flush_word()
            finalize_segment()
            i += 1
            continue

        if c == "$" and i + 1 < n and text[i + 1] == "(":
            start_word()
            cur.literal = False
            inner, end = find_matching_paren(text, i + 1)
            tokenize_and_scan(inner, base, top_cwd, nested=True)
            cur.text += text[i:end]
            i = end
            continue

        if c == "(":
            # Bare subshell grouping. Finish whatever segment/word precedes
            # it (rare to have one; usually parens open at segment start),
            # recursively scan the inner text with the *current* base
            # (push), and do not let anything inside leak back out (pop is
            # implicit: Python's call-by-value on the base string/None).
            flush_word()
            finalize_segment()
            inner, end = find_matching_paren(text, i)
            tokenize_and_scan(inner, base, top_cwd, nested=True)
            i = end
            continue

        if c == ")":
            # An unmatched ')' at top level (never reachable from inside a
            # find_matching_paren-extracted span, since that extraction
            # stops before its own closing paren) is legal bash only as a
            # case-pattern terminator (e.g. `1) echo a ;;`), so treat it as
            # a plain segment separator rather than a parse error. An
            # unmatched '(' is still a genuine parse error (no legal bash
            # construct opens a paren with no matching close at top level).
            flush_word()
            finalize_segment()
            i += 1
            continue

        if c == "`":
            # Bare (unquoted) backtick substitution: same recursion as the
            # $( ) case just above, delimited by an unescaped backtick.
            start_word()
            cur.literal = False
            inner, end = find_matching_backtick(text, i)
            tokenize_and_scan(inner, base, top_cwd, nested=True)
            cur.text += text[i:end]
            i = end
            continue

        # A digit only starts a descriptor at the start of a word: a digit
        # glued to the end of a word (v2>f) is part of that word.
        if c in (">", "<") or (c.isdigit() and cur is None):
            m = match_redirect(text, i)
            if m is not None:
                op_text, end, digit_prefix = m
                if (cur is not None and want_target is None and cur.literal and
                        NAMED_FD_RE.match(cur.text) and text[:i].endswith(cur.text)):
                    # {fd} touching the operator is the redirect's descriptor only
                    # when the raw text before '{' starts a word; an escaped or
                    # partly quoted {fd} stays a word (bash copies to that file).
                    fd_start = i - len(cur.text)
                    if fd_start == 0 or text[fd_start - 1] in " \t\n;&|(":
                        cur = None  # {fd} touching the operator: the redirect's descriptor
                flush_word()
                op_base = op_text.lstrip("0123456789")
                if op_base in ("<(", ">("):
                    # process substitution: skip as a nested segment group.
                    # After a redirect operator it is that operator's
                    # target, so the next word stays a command word.
                    want_target = None
                    inner, pend = find_matching_paren(text, end - 1)
                    tokenize_and_scan(inner, base, top_cwd, nested=True)
                    i = pend
                    continue
                if op_base in ("<<", "<<-"):
                    strip_tabs = op_base == "<<-"
                    i = end
                    delim, i = parse_heredoc_delimiter(text, i)
                    pending_heredocs.append((delim, strip_tabs))
                    seg.tokens.append(("op", op_text))
                    want_target = None
                    continue
                seg.tokens.append(("op", op_text))
                want_target = op_base if op_base in REDIRECT_CONSUMES else None
                i = end
                continue
            # digit not forming a redirect: ordinary word character.
            start_word()
            cur.text += c
            i += 1
            continue

        if c in ("*", "?", "["):
            start_word()
            cur.literal = False
            cur.text += c
            i += 1
            continue

        start_word()
        if c == "$":
            cur.unquoted_dollar = True
        cur.text += c
        i += 1

    if pending_heredocs:
        raise ParseError("unterminated heredoc")
    finalize_segment()

    single_segment = not nested and len(segments) == 1
    for segment in segments:
        after = process_segment(segment, base, top_cwd, single_segment)
        if segment.dup_words:
            # bash takes a ">&" word as the redirect target, so judge the
            # command without it too.
            segment.targets |= segment.dup_words
            if process_segment(segment, base, top_cwd, single_segment) != after:
                after = None
        base = after
    return None


def leading_command_word(tokens):
    """Return (index_of_command_word, is_cd_like) skipping VAR=x assigns
    and known prefix words / timeout <duration>."""
    idx = 0
    n = len(tokens)
    while idx < n:
        kind, tok = tokens[idx]
        if kind != "word":
            return None
        if tok.literal and re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', tok.text):
            idx += 1
            continue
        break
    if idx >= n:
        return None
    kind, tok = tokens[idx]
    if kind != "word":
        return None
    word = tok.text
    if word == "timeout":
        idx += 1
        # skip the duration argument, if present
        if idx < n and tokens[idx][0] == "word":
            idx += 1
        if idx < n and tokens[idx][0] == "word":
            return idx
        return None
    if word in PREFIX_WORDS:
        idx += 1
        while idx < n and tokens[idx][0] == "word" and tokens[idx][1].literal and \
                re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', tokens[idx][1].text):
            idx += 1
        if idx < n and tokens[idx][0] == "word":
            return idx
        return None
    return idx


def expand_home(p):
    if p == "~" or p.startswith("~/"):
        home = os.environ.get("HOME", "")
        return home + p[1:]
    return p


def nearest_existing_dir(path):
    """Walk up from path until an existing directory is found, so a
    repository lookup for a target under a not-yet-created directory (e.g.
    newdir/x.md) still runs from a real ancestor instead of failing on a
    missing cwd."""
    d = path
    while d and not os.path.isdir(d):
        parent = os.path.dirname(d)
        if parent == d:
            return d
        d = parent
    return d


def overwrite_reason(realpath, mechanism):
    """The deny reason for a candidate target inside a non-ignored
    repository. Main-thread calls get one unified reason (used for
    overwrite, new-file, append, and the git-error fail-closed path);
    subagent calls keep today's overwrite reason unchanged."""
    if MAIN_THREAD:
        return (
            "shell-write-guard: main-thread shell writes to repository "
            "files are not allowed (%s, mechanism: %s). Use the Edit or "
            "Write tool (the inline-edit guard counts those edits) or "
            "dispatch an implementer." % (realpath, mechanism)
        )
    return (
        "shell-write-guard: this command would overwrite the existing repo "
        "file %s (mechanism: %s). Read it with the Read tool and change it "
        "with the Edit or Write tool; use >> if you meant to append."
        % (realpath, mechanism)
    )


def climbs_under_tmp(text):
    """True for a /tmp/ path with a ".." component: it can climb out of /tmp."""
    return text.startswith("/tmp/") and ".." in text.split("/")


def is_safe_tmp(text):
    """True for a /tmp/ path that cannot climb out of /tmp."""
    return text.startswith("/tmp/") and not climbs_under_tmp(text)


def deny_not_literal(text):
    raise DenyFound(
        "shell-write-guard: the write target %s is not a literal path "
        "(a variable, command substitution, or glob), so it cannot be "
        "checked -- target must be a literal path; write to a literal "
        "path under /tmp or use the Write tool." % text
    )


TV_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)")
TV_ASSIGN = re.compile(
    r"(?<![A-Za-z0-9_$\{\-=])([A-Za-z_][A-Za-z0-9_]*)="
    r"(?:\"([^\"$`\\]*)\"|'([^'$`\\]*)'|([^\s;&|<>()\"'$`\\]+))(?=[\s;&|)]|$)")


def written_out(token, base):
    """The absolute paths a target names once the plain values the command
    sets are written into it; empty when any part cannot be read."""
    if "$" not in token.text or (token.literal and not token.unquoted_dollar):
        return []
    values = {m[1]: m[2] or m[3] or m[4] or ""
              for m in TV_ASSIGN.finditer(os.environ.get("SWG_COMMAND", ""))}
    expanded = TV_REF.sub(lambda m: values.get(m[1] or m[2], m[0]), token.text)
    if "$" in expanded or "`" in expanded:
        return []
    # An unquoted value is also judged whole, so a value with a space is one path.
    words = (expanded.split() + [expanded.strip()]) if token.unquoted_dollar else [expanded]
    paths = []
    for word in words:
        if not word or re.fullmatch(r"\d+-?|-", word):
            continue
        if word.startswith("/dev/") and ".." not in word.split("/"):
            continue
        path = expand_home(word)
        if not os.path.isabs(path):
            if base is None:
                continue
            path = os.path.join(base, path)
        paths.append(os.path.normpath(path))
    return paths


def check_candidate(raw_token, mechanism, base, top_cwd, reads_only=False):
    """raw_token: Token. Denies via DenyFound, or returns (allow).

    A non-literal token passes only the /dev/ and safe /tmp/ rules. An
    unquoted_dollar token (unquoted "$") must pass the same rules, then still
    goes through the literal path below, so a /tmp/ target is not returned early.
    A /tmp/ or /dev/ token is also denied when its written-out values lead into a repository.
    """
    # reads_only marks a cp-family source, not a write target, so the written-out check is skipped.
    if not reads_only and raw_token.text.startswith(("/tmp/", "/dev/")):
        for path in written_out(raw_token, None):
            if not rv_outside_every_repo(path):
                deny_not_literal(raw_token.text)

    if not raw_token.literal:
        text = raw_token.text
        if text.startswith("/dev/") or is_safe_tmp(text):
            return
        deny_not_literal(text)

    text = raw_token.text
    if text.startswith("/dev/"):
        return
    if raw_token.unquoted_dollar and not is_safe_tmp(text):
        deny_not_literal(text)

    if base is None and not text.startswith("/"):
        raise ParseError("unresolvable working directory after cd")
    if base is not None and not os.path.isabs(base):
        raise ParseError("unresolvable working directory")

    expanded = expand_home(text)
    if os.path.isabs(expanded):
        path = os.path.normpath(expanded)
    else:
        path = os.path.normpath(os.path.join(base, expanded))

    realpath = os.path.realpath(path)
    if not os.path.isfile(realpath) and not MAIN_THREAD:
        return

    lookup_dir = nearest_existing_dir(os.path.dirname(realpath))
    try:
        top = subprocess.run(
            ["git", "-C", lookup_dir, "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=2,
        )
    except Exception:
        raise DenyFound(overwrite_reason(realpath, mechanism))
    if top.returncode != 0:
        return

    top_dir = top.stdout.strip()
    try:
        ignore = subprocess.run(
            ["git", "-C", top_dir, "check-ignore", "-q", "--", realpath],
            capture_output=True, text=True, timeout=2,
        )
    except Exception:
        ignore = None

    if ignore is not None and ignore.returncode == 0:
        return

    raise DenyFound(overwrite_reason(realpath, mechanism))


def is_gitignore_worktrees_append(tokens, i, base, top_cwd, single_segment):
    """True only for the one allowed main-thread shape: the whole command is
    a single segment that is exactly `echo` or `printf` with the literal
    payload `.worktrees/` (quoted or bare), followed by `>>` and a literal
    target that resolves to the top-level .gitignore. tokens[i] is the
    redirect operator. single_segment is False when the command has any
    other segment (after `;`, `&&`, `||`, `|`, `&`, or a newline), and also
    when the scan is nested (a subshell, a command substitution, or a
    bash -c or eval body): tokenize_and_scan computes it that way.
    Every other shape returns False, so the caller falls through to
    check_candidate and its deny."""
    if not MAIN_THREAD or not single_segment or len(tokens) != 4 or i != 2:
        return False
    (k0, cmd), (k1, payload), (k2, op), (k3, target) = tokens
    if k0 != "word" or k1 != "word" or k2 != "op" or k3 != "word":
        return False
    if op != ">>" or not cmd.literal or cmd.text not in ("echo", "printf"):
        return False
    if not payload.literal or payload.text != ".worktrees/":
        return False
    if not target.literal or target.unquoted_dollar:
        return False

    expanded = expand_home(target.text)
    if os.path.isabs(expanded):
        path = os.path.normpath(expanded)
    elif base is None or not os.path.isabs(base):
        return False
    else:
        path = os.path.normpath(os.path.join(base, expanded))
    # A missing file or a symlink is not the plain top-level file; it
    # falls through to check_candidate.
    if not os.path.isfile(path) or os.path.islink(path):
        return False

    try:
        top = subprocess.run(
            ["git", "-C", top_cwd, "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=2,
        )
    except Exception:
        return False
    if top.returncode != 0:
        return False

    top_gitignore = os.path.join(
        os.path.realpath(top.stdout.strip()), ".gitignore")
    target_file = os.path.join(
        os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    return target_file == top_gitignore


def is_flag(tok):
    return tok.literal and tok.text.startswith("-") and tok.text != "-"


def words_only(tokens):
    return [tok for kind, tok in tokens if kind == "word"]


def check_tee(args, base, top_cwd):
    append = any(a.literal and a.text in ("-a", "--append") for a in args)
    if append and not MAIN_THREAD:
        return
    for a in args:
        if is_flag(a):
            continue
        check_candidate(a, "tee", base, top_cwd)


def check_sed(args, base, top_cwd):
    inplace = False
    has_e_or_f = False
    for a in args:
        if not a.literal:
            continue
        t = a.text
        if t in ("-i", "--in-place") or t.startswith("--in-place="):
            inplace = True
        elif re.match(r'^-[A-Za-z]*i', t) and t not in ("-e", "-f"):
            inplace = True
        if t in ("-e", "--expression", "-f", "--file"):
            has_e_or_f = True
    if not inplace:
        return
    non_flags = []
    skip_next = False
    for a in args:
        if skip_next:
            skip_next = False
            continue
        if is_flag(a):
            if a.literal and a.text in ("-e", "--expression", "-f", "--file"):
                skip_next = True
            continue
        non_flags.append(a)
    if not has_e_or_f and non_flags:
        non_flags = non_flags[1:]
    for a in non_flags:
        check_candidate(a, "sed -i", base, top_cwd)


def check_perl_ruby(cmd_word, args, base, top_cwd):
    inplace = any(a.literal and re.match(r'^-[A-Za-z]*i', a.text) for a in args)
    if not inplace:
        return
    skip_next = False
    for a in args:
        if skip_next:
            skip_next = False
            continue
        if is_flag(a):
            if a.literal and a.text in ("-e", "-E"):
                skip_next = True
            continue
        check_candidate(a, "%s -i" % cmd_word, base, top_cwd)


def check_target_dir_dollar(text, unquoted_dollar):
    """An unquoted "$" in a cp -t or --target-directory= directory must pass
    the dollar rule itself, before any source is looked at. The directory is
    not a file target, so it is not run through check_candidate."""
    if not unquoted_dollar:
        return
    if text.startswith("/dev/") or is_safe_tmp(text):
        return
    deny_not_literal(text)


def check_cp_family(cmd_word, args, base, top_cwd):
    force = any(
        a.literal and (a.text in ("-f", "-sf", "-fs", "--force") or
                        (a.text.startswith("-") and not a.text.startswith("--") and "f" in a.text[1:]))
        for a in args
    )
    active = force if cmd_word == "ln" else True
    if not active:
        return

    target_dir = None
    target_unquoted_dollar = False  # the directory token's unquoted_dollar field
    non_flags = []
    k = 0
    while k < len(args):
        a = args[k]
        if a.literal and a.text == "--":
            k += 1
            non_flags.extend(args[k:])
            break
        if a.text.startswith("--target-directory="):
            if not a.literal and climbs_under_tmp(a.text.split("=", 1)[1]):
                deny_not_literal(a.text.split("=", 1)[1])
            check_target_dir_dollar(a.text.split("=", 1)[1], a.unquoted_dollar)
        if a.literal and (a.text == "-t" or a.text.startswith("--target-directory=")):
            if a.text == "-t" and k + 1 < len(args):
                nxt = args[k + 1]
                # rsync -t means --times, not a target directory: skip the
                # climb check and the unquoted_dollar check on the word after
                # it, though the loop still reads that word as a value.
                if cmd_word != "rsync" and not nxt.literal and climbs_under_tmp(nxt.text):
                    deny_not_literal(nxt.text)
                if cmd_word != "rsync":
                    check_target_dir_dollar(nxt.text, nxt.unquoted_dollar)
                target_dir = nxt.text if nxt.literal else None
                target_unquoted_dollar = nxt.unquoted_dollar and cmd_word != "rsync"
                k += 2
                continue
            elif a.text.startswith("--target-directory="):
                target_dir = a.text.split("=", 1)[1]
                target_unquoted_dollar = a.unquoted_dollar
                k += 1
                continue
        if is_flag(a):
            k += 1
            continue
        non_flags.append(a)
        k += 1

    if cmd_word == "rsync" and any(a.literal and a.text == "-t" for a in args):
        # The loop above consumes the word after -t for every command, but
        # rsync -t means --times and takes no value, so the destination may be
        # the word the loop consumed. Check the last non-flag word, whichever it is.
        last_word = None
        for a in args:
            if not is_flag(a):
                last_word = a
        if last_word is not None and last_word.unquoted_dollar:
            check_candidate(last_word, cmd_word, base, top_cwd)

    if target_dir is not None:
        for src in non_flags:
            # For rsync, the last word is the destination even when -t consumed the word before it.
            reads_only = cmd_word != "rsync" or src is not non_flags[-1]
            if not src.literal:
                check_candidate(src, cmd_word, base, top_cwd, reads_only=reads_only)
                continue
            # target_unquoted_dollar stays: a source whose basename is ".." still
            # yields a dest_text that the dollar rule must see.
            dest_text = target_dir.rstrip("/") + "/" + os.path.basename(src.text)
            check_candidate(Token(dest_text, True, target_unquoted_dollar), cmd_word, base, top_cwd)
        return

    if not non_flags or (cmd_word == "ln" and not force):
        return

    dest = non_flags[-1]
    sources = non_flags[:-1]
    if not dest.literal:
        if sources:
            check_candidate(dest, cmd_word, base, top_cwd)
        return

    dest_path = dest.text
    if not os.path.isabs(expand_home(dest_path)):
        resolved_base = base if base else top_cwd
        dest_abs = os.path.normpath(os.path.join(resolved_base, expand_home(dest_path)))
    else:
        dest_abs = os.path.normpath(expand_home(dest_path))
    is_dir = os.path.isdir(os.path.realpath(dest_abs))
    if is_dir and sources:
        for src in sources:
            if not src.literal:
                check_candidate(src, cmd_word, base, top_cwd, reads_only=True)
                continue
            dest_text = dest_path.rstrip("/") + "/" + os.path.basename(src.text)
            check_candidate(Token(dest_text, True, dest.unquoted_dollar), cmd_word, base, top_cwd)
    elif sources:
        check_candidate(dest, cmd_word, base, top_cwd)


def check_dd(args, base, top_cwd):
    for a in args:
        if a.literal:
            m = re.match(r'^of=(.+)$', a.text)
            if m:
                check_candidate(Token(m.group(1), True, a.unquoted_dollar), "dd", base, top_cwd)
        else:
            if a.text.startswith("of="):
                check_candidate(Token(a.text[3:], False, a.unquoted_dollar), "dd", base, top_cwd)


def check_truncate(args, base, top_cwd):
    skip_next = False
    for a in args:
        if skip_next:
            skip_next = False
            continue
        if is_flag(a):
            if a.literal and a.text in ("-s", "--size"):
                skip_next = True
            continue
        check_candidate(a, "truncate", base, top_cwd)


def check_interpreter(cmd_word, args, segment, base, top_cwd):
    # python/python2/python3 take inline code via -c; node/nodejs have no
    # -c flag and instead take it via -e/--eval or -p/--print.
    inline_flags = ("-c",) if cmd_word.startswith("python") else \
        ("-e", "--eval", "-p", "--print")
    inspect_text = []
    skip_next = False
    for a in args:
        if skip_next:
            inspect_text.append(a.text)
            skip_next = False
            continue
        if a.literal and a.text in inline_flags:
            skip_next = True
            continue
    for body in segment.heredoc_bodies:
        inspect_text.append(body)
    joined = "\n".join(inspect_text)
    if joined:
        scan_interpreter_snippet(joined, base, top_cwd)


def check_nested_shells(tokens, base, top_cwd):
    i = 0
    n = len(tokens)
    while i < n:
        kind, tok = tokens[i]
        if kind == "word" and tok.literal and tok.text in NESTED_SHELLS:
            if (i + 1 < n and tokens[i + 1][0] == "word" and
                    tokens[i + 1][1].literal and tokens[i + 1][1].text == "-c" and
                    i + 2 < n and tokens[i + 2][0] == "word"):
                nested_text = tokens[i + 2][1].text
                tokenize_and_scan(nested_text, base, top_cwd, nested=True)
        if kind == "word" and tok.literal and tok.text == "eval":
            rest_words = [t.text for t in words_only(tokens[i + 1:])]
            if rest_words:
                tokenize_and_scan(" ".join(rest_words), base, top_cwd, nested=True)
        i += 1


def check_redirects(raw, segment, base, top_cwd, single_segment):
    for i, (kind, val) in enumerate(raw):
        if kind != "op" or (i + 1) not in segment.targets:
            continue
        base_op = val.lstrip("0123456789")
        is_write_redirect = base_op in WRITE_REDIRECT_OPS or \
            (MAIN_THREAD and base_op in MAIN_THREAD_APPEND_OPS)
        if not is_write_redirect:
            continue
        target = raw[i + 1][1]
        if base_op == ">&" and re.fullmatch(r'\d+-?|-', target.text):
            continue  # fd operand (N, N-, or -), not a file
        if i + 1 in segment.dup_words:
            for path in written_out(target, base):
                check_candidate(Token(path), "redirect", base, top_cwd)
        elif not is_gitignore_worktrees_append(raw, i, base, top_cwd, single_segment):
            check_candidate(target, "redirect", base, top_cwd)


def process_segment(segment, base, top_cwd, single_segment):
    raw = segment.tokens

    # Redirect candidates are checked on the raw tokens before any
    # command-word branch can return, on every segment regardless of
    # command word.
    check_redirects(raw, segment, base, top_cwd, single_segment)

    # Command words: redirect operators and their target words are removed.
    tokens = [tok for idx, tok in enumerate(raw)
              if tok[0] == "word" and idx not in segment.targets]

    cmd_idx = leading_command_word(tokens)
    cmd_word = None
    if cmd_idx is not None:
        kind, tok = tokens[cmd_idx]
        cmd_word = tok.text if tok.literal else None

    # --- cd / pushd / popd base tracking -----------------------------
    if cmd_word in ("cd", "pushd", "popd"):
        args = words_only(tokens[cmd_idx + 1:])
        if cmd_word == "popd":
            return None
        if not args or args[0].text == "~":
            return os.environ.get("HOME", "") or None
        arg = args[0]
        if arg.text == "-" or not arg.literal:
            return None
        if base is None:
            raise ParseError("unresolvable working directory after cd")
        return os.path.normpath(os.path.join(base, expand_home(arg.text)))

    # --- mechanism-specific candidates: each branch is a dispatch to its
    # own check_<mechanism>() function; process_segment itself is just the
    # dispatch skeleton. -------------------------------------------------
    if cmd_word == "tee":
        check_tee(words_only(tokens[cmd_idx + 1:]), base, top_cwd)
    elif cmd_word == "sed":
        check_sed(words_only(tokens[cmd_idx + 1:]), base, top_cwd)
    elif cmd_word in ("perl", "ruby"):
        check_perl_ruby(cmd_word, words_only(tokens[cmd_idx + 1:]), base, top_cwd)
    elif cmd_word in ("cp", "mv", "install", "rsync", "ln"):
        check_cp_family(cmd_word, words_only(tokens[cmd_idx + 1:]), base, top_cwd)
    elif cmd_word == "dd":
        check_dd(words_only(tokens[cmd_idx + 1:]), base, top_cwd)
    elif cmd_word == "truncate":
        check_truncate(words_only(tokens[cmd_idx + 1:]), base, top_cwd)
    elif cmd_word in INTERPRETERS:
        check_interpreter(cmd_word, words_only(tokens[cmd_idx + 1:]), segment, base, top_cwd)

    # --- nested shells and eval -----------------------------------------
    check_nested_shells(tokens, base, top_cwd)

    return base


# Write-mode chars matched in an interpreter open() call: "w" for every
# caller; main-thread calls additionally count "a" (append) and "x"
# (exclusive create) as write modes, since those are also the main-thread
# write shapes this guard denies on repository paths.
_WRITE_MODE_CHARS = "wax" if MAIN_THREAD else "w"
WRITE_MODE_LITERAL_RE = re.compile(
    r'open\(\s*([\'"])(?P<path>[^\'"]*)\1\s*,\s*(mode\s*=\s*)?([\'"])[%s][^\'"]*\4'
    % _WRITE_MODE_CHARS
)
WRITE_MODE_NONLITERAL_RE = re.compile(
    r'open\(\s*(?P<expr>[^\'"\s,)][^,)]*)\s*,\s*(mode\s*=\s*)?([\'"])[%s]'
    % _WRITE_MODE_CHARS
)
WRITEFILESYNC_RE = re.compile(
    r'writeFileSync\(\s*([\'"])(?P<path>[^\'"]*)\1'
)


IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


def resolve_interpreter_target(expr, preceding_text):
    """Resolve a non-literal open()/writeFileSync() target expression.

    Returns ('literal', text) if a preceding plain-string assignment
    resolves a bare identifier, ('allow', None) if an f-string's literal
    prefix (before the first { or the whole body) is under /tmp/ or /dev/
    and, for /tmp/ only, the body has no ".." path component, or
    ('nonliteral', raw_text) otherwise -- including a /tmp/ f-string whose
    body climbs with "..". The closing quote is stripped from the body
    before the climb check, so a trailing ".." component is seen.
    """
    if IDENT_RE.match(expr):
        # Last single-line, plain-string (no f/r/b prefix) assignment to
        # this identifier before the open( call wins -- most recent
        # assignment reflects what the interpreter would actually see.
        assign_re = re.compile(
            r'(?<![A-Za-z0-9_])' + re.escape(expr) +
            r'\s*=\s*([\'"])((?:(?!\1)[^\n])*)\1(?!\s*[\'"])'
        )
        last = None
        for m in assign_re.finditer(preceding_text):
            # Reject an f/r/b-prefixed literal immediately before the
            # matched quote (e.g. `p = f'...'` must not resolve as plain).
            start = m.start(1)
            if start > 0 and preceding_text[start - 1] in "fFrRbB":
                continue
            last = m
        if last is not None:
            return ("literal", last.group(2))
        return ("nonliteral", expr)

    m = re.match(r'^[fF]([\'"])(.*)$', expr, re.DOTALL)
    if m:
        quote = m.group(1)
        body = m.group(2).rstrip()
        if body.endswith(quote):
            body = body[:-1]
        brace_idx = body.find("{")
        prefix = body[:brace_idx] if brace_idx != -1 else body.rstrip(quote)
        if climbs_under_tmp(body):
            return ("nonliteral", expr)
        if prefix.startswith("/tmp/") or prefix.startswith("/dev/"):
            return ("allow", None)
        return ("nonliteral", expr)

    return ("nonliteral", expr)


def scan_interpreter_snippet(text, base, top_cwd):
    for m in WRITE_MODE_LITERAL_RE.finditer(text):
        check_candidate(Token(m.group("path"), True), "interpreter open()", base, top_cwd)
    for m in WRITE_MODE_NONLITERAL_RE.finditer(text):
        expr = m.group("expr")
        if re.match(r'^[\'"]', expr):
            continue
        kind, val = resolve_interpreter_target(expr, text[:m.start()])
        if kind == "literal":
            check_candidate(Token(val, True), "interpreter open()", base, top_cwd)
        elif kind == "allow":
            continue
        else:
            check_candidate(Token(expr, False), "interpreter open()", base, top_cwd)
    for m in WRITEFILESYNC_RE.finditer(text):
        check_candidate(Token(m.group("path"), True), "writeFileSync()", base, top_cwd)


# Variable rule: resolve_variable_targets finds the redirect targets that use
# a variable which the same command sets to a plain path outside every git
# repository, and returns the command forms the scanner must judge. Anything
# it does not recognize returns the command alone, so the scanner below
# judges it as before.
import stat


class RvUnrecognized(Exception):
    """The variable rule does not recognize this command."""


class RvWord:
    """One source word: its span, raw text and parts (lit text or ref name)."""

    def __init__(self, start, raw, parts):
        self.start = start
        self.end = start + len(raw)
        self.raw = raw
        self.parts = parts
        self.cut = None
        self.bare_ref = False  # a reference stands outside double quotes

    def text(self):
        return "".join(text for kind, text in self.parts if kind == "lit")

    def has_ref(self):
        return any(kind == "ref" for kind, _ in self.parts)


class RvSeg:
    """Words, redirects (target words; None for a heredoc or >&N) and separator."""

    def __init__(self):
        self.words = []
        self.redirects = []
        self.sep = None


RV_BOUNDARY = " \t\n;&|<>"
RV_PLAIN_BAD = "`\\#^*?[]~{}()"
RV_VALUE_BAD = set("$`\\'\"*?[]{}~!()|^#<>\n\0")
# An unquoted reference in a target is cleared only for such a value: zsh and
# bash options can split a value at IFS characters or expand it as a pattern.
RV_BARE_VALUE = re.compile(r"[A-Za-z0-9_./-]+")
RV_REF_BRACED = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
RV_REF_PLAIN = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")
RV_ASSIGN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=")
RV_PREFIX_ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
RV_FD = re.compile(r"[0-9]+(?=[<>])")
RV_DUP_FD = re.compile(r"[0-9]+(?![^ \t\n;&|<>])")
RV_NUM_GLOB = re.compile(r"<[0-9]*-[0-9]*>")
RV_HEREDOC_DELIM = re.compile(r"'[^'\n]+'|\"[^\"$`\\\n]+\"")
RV_PRINTF_FORM = re.compile(r"(?:[^%]|%[sb%])*")
RV_REFUSED = set((
    "_ PATH IFS HOME PWD OLDPWD CDPATH RANDOM SRANDOM SECONDS EPOCHSECONDS "
    "EPOCHREALTIME LINENO UID EUID GID EGID PPID GROUPS SHLVL SHELLOPTS "
    "BASHOPTS HISTCMD FUNCNAME DIRSTACK PIPESTATUS HOSTNAME OSTYPE MACHTYPE "
    "HOSTTYPE COLUMNS LINES OPTIND OPTARG REPLY ERRNO USERNAME TTY TTYIDLE "
    "ARGC NULLCMD READNULLCMD MATCH MBEGIN MEND HISTSIZE SAVEHIST FUNCNEST "
    "TRY_BLOCK_ERROR TRY_BLOCK_INTERRUPT HISTFILESIZE TMOUT MAILCHECK "
    "KEYTIMEOUT LISTMAX LOGCHECK DIRSTACKSIZE status pipestatus argv path "
    "cdpath fpath manpath module_path prompt psvar options commands functions "
    "aliases builtins parameters modules dirstack history historywords signals "
    "funcstack functrace histchars watch WATCH mailpath fignore FIGNORE FPATH "
    "MANPATH MAILPATH MODULE_PATH PSVAR PROMPT PROMPT2 PROMPT3 PROMPT4 PS1 "
    "PS2 PS3 PS4 SPROMPT HISTCHARS KEYBOARD_HACK LANG TERM WORDCHARS OPTERR "
    "SHELL POSIXLY_CORRECT jobdirs jobstates jobtexts keymaps langinfo mapfile "
    "nameddirs userdirs usergroups sysparams epochtime errnos funcfiletrace "
    "funcsourcetrace functions_source galiases reswords saliases patchars "
    "termcap terminfo widgets ZSH_EVAL_CONTEXT BASHPID auto_resume "
    "ZLE_RPROMPT_INDENT RPS1 RPS2 RPROMPT RPROMPT2").split())
RV_SAFE = {"echo", "printf", "cat", "mkdir", "true", "false", ":", "ls",
           "pwd", "head", "tail", "wc", "grep", "date"}
RV_KEYWORDS = set((
    "if then else elif fi for while until do done case esac select function "
    "coproc repeat foreach end time [[ nocorrect noglob").split())


def rv_skip_blanks(s, i):
    while i < len(s) and s[i] in " \t":
        i += 1
    return i


def rv_flush(parts, lit):
    if lit:
        parts.append(("lit", "".join(lit)))
        lit.clear()


def rv_read_ref(s, j):
    """Return (name, end) for the $NAME or ${NAME} at s[j]."""
    m = RV_REF_BRACED.match(s, j) or RV_REF_PLAIN.match(s, j)
    if m is None or s[m.end():m.end() + 1] in ("[", ":"):
        raise RvUnrecognized("dollar form is not $NAME or ${NAME}")
    return m.group(1), m.end()


def rv_add_ref(s, j, parts, lit):
    """Record the $NAME or ${NAME} at s[j] as a ref part; return the end."""
    name, end = rv_read_ref(s, j)
    rv_flush(parts, lit)
    parts.append(("ref", name))
    return end


def rv_read_double(s, j, is_target, parts, lit):
    """Read double-quoted text from s[j] (after the quote); return the end."""
    while j < len(s) and s[j] != '"':
        c = s[j]
        if c == "\\":
            if is_target or j + 1 >= len(s):
                raise RvUnrecognized("backslash in a redirect target")
            lit.append(s[j:j + 2])
            j += 2
        elif c == "`":
            raise RvUnrecognized("backtick")
        elif c == "$":
            j = rv_add_ref(s, j, parts, lit)
        else:
            lit.append(c)
            j += 1
    if j >= len(s):
        raise RvUnrecognized("unterminated double quote")
    return j + 1


def rv_read_word(s, i, is_target):
    """Read one word from s[i:] up to an unquoted boundary."""
    parts, lit, j = [], [], i
    bare_ref = False
    while j < len(s) and s[j] not in RV_BOUNDARY:
        c = s[j]
        if c == "'":
            end = s.find("'", j + 1)
            if end < 0:
                raise RvUnrecognized("unterminated single quote")
            lit.append(s[j + 1:end])
            j = end + 1
        elif c == '"':
            j = rv_read_double(s, j + 1, is_target, parts, lit)
        elif c == "$":
            bare_ref = True
            j = rv_add_ref(s, j, parts, lit)
        elif c in RV_PLAIN_BAD or (j == i and c in "=!"):
            raise RvUnrecognized("unrecognized character")
        else:
            lit.append(c)
            j += 1
    if is_target and RV_NUM_GLOB.match(s, j):
        raise RvUnrecognized("target directly followed by a numeric glob")
    rv_flush(parts, lit)
    word = RvWord(i, s[i:j], parts)
    word.bare_ref = bare_ref
    return word


def rv_target(s, i, seg, start):
    word = rv_read_word(s, rv_skip_blanks(s, i), True)
    if not word.raw:
        raise RvUnrecognized("redirect without a target word")
    word.cut = start
    seg.redirects.append(word)
    return word.end


def rv_skip_bodies(s, i, pending):
    """Skip heredoc bodies and terminator lines starting at s[i]."""
    for delim, strip in pending:
        i, _ = consume_heredoc_body(s, i, delim, strip, False)
    return i


def rv_heredoc(s, i, seg, pending):
    strip = s.startswith("<<-", i)
    word = rv_read_word(s, rv_skip_blanks(s, i + (3 if strip else 2)), False)
    if not RV_HEREDOC_DELIM.fullmatch(word.raw):
        raise RvUnrecognized("heredoc delimiter is not one quoted word")
    pending.append((word.raw[1:-1], strip))
    seg.redirects.append(None)
    return word.end


def rv_redirect(s, i, seg, pending):
    start = i
    fd = RV_FD.match(s, i)
    if fd:
        if s[fd.end()] == "<":
            raise RvUnrecognized("input redirect with a descriptor")
        i = fd.end()
    if s.startswith("<<", i):
        return rv_heredoc(s, i, seg, pending)
    if s[i] == "<":
        return rv_target(s, i + 1, seg, start)
    if s.startswith(">&", i):
        dup = RV_DUP_FD.match(s, i + 2)
        if dup is None:
            raise RvUnrecognized("duplicate without a digit")
        seg.redirects.append(None)
        return dup.end()
    for op in ("&>>", "&>", ">>", ">|", ">"):
        if s.startswith(op, i):
            return rv_target(s, i + len(op), seg, start)
    raise RvUnrecognized("unexpected redirect")


def rv_close(segs, sep):
    segs[-1].sep = sep
    segs.append(RvSeg())


def rv_scan(s):
    """Split the whole command into segments; raise on anything unlisted."""
    segs = [RvSeg()]
    pending = []
    i = 0
    while i < len(s):
        start = i
        c = s[i]
        if c in " \t":
            i += 1
        elif c == "\n":
            if pending:
                i = rv_skip_bodies(s, i + 1, pending)
                pending = []
            else:
                i += 1
            if segs[-1].words or segs[-1].redirects:
                rv_close(segs, "\n")
        elif s.startswith("&&", i) or s.startswith("||", i):
            rv_close(segs, s[i:i + 2])
            i += 2
        elif c in ";|":
            rv_close(segs, c)
            i += 1
        elif c in "&<>" or RV_FD.match(s, i):
            i = rv_redirect(s, i, segs[-1], pending)
        else:
            word = rv_read_word(s, i, False)
            segs[-1].words.append(word)
            i = word.end
        if pending and "\n" in s[start:i]:
            raise RvUnrecognized("newline inside a word before a heredoc body")
    if pending:
        raise RvUnrecognized("unterminated heredoc")
    if not segs[-1].words and not segs[-1].redirects:
        segs.pop()
        if not segs or segs[-1].sep not in (";", "\n"):
            raise RvUnrecognized("empty segment")
    if any(not seg.words and not seg.redirects for seg in segs):
        raise RvUnrecognized("empty segment")
    return segs


def rv_assign_body(seg):
    """Return the NAME=value words of an assignment segment, else None."""
    words = seg.words
    body = words[1:] if words and words[0].raw == "export" else words
    if body and all(RV_ASSIGN.match(w.raw) for w in body):
        return body
    return None


def rv_value_ok(text):
    if (not text or text[0] in " \t" or text[-1] in " \t"
            or text.startswith("=") or RV_VALUE_BAD & set(text)):
        return False
    return ".." not in text.split("/")


def rv_record(word, values):
    name = RV_ASSIGN.match(word.raw).group(1)
    if (name in values or name in RV_REFUSED
            or name.startswith(("BASH", "ZSH", "zsh_", "LC_", "dis_", "COMP_",
                                "READLINE_"))):
        raise RvUnrecognized("refused or repeated assignment name")
    value = rv_read_word(word.raw[len(name) + 1:], 0, False)
    if value.has_ref() or not rv_value_ok(value.text()):
        raise RvUnrecognized("assigned value is not a plain path")
    values[name] = value.text()


def rv_check_command(seg):
    if seg.words:
        name = seg.words[0].raw
        if (RV_PREFIX_ASSIGN.match(name) or re.search(r"[\"'$]", name)
                or name in RV_KEYWORDS):
            raise RvUnrecognized("command word not recognized")


def rv_safe_printf(words):
    if len(words) < 2 or "$" in words[1].raw:
        return False
    text = words[1].text()
    return not text.startswith("-") and RV_PRINTF_FORM.fullmatch(text) is not None


def rv_marks(seg):
    """True when the segment's command word is unsafe for later targets."""
    if not seg.words:
        return False
    name = seg.words[0].raw
    if name == "printf":
        return not rv_safe_printf(seg.words)
    return name not in RV_SAFE


def rv_target_path(word, values):
    """Return the target's value and suffix as written, not joined with cwd."""
    parts = word.parts
    if not parts or parts[0][0] != "ref":
        raise RvUnrecognized("variable target does not start with a reference")
    name = parts[0][1]
    rest = parts[1:]
    if name not in values or any(kind != "lit" for kind, _ in rest):
        raise RvUnrecognized("variable target is not an assigned name")
    if word.bare_ref and not RV_BARE_VALUE.fullmatch(values[name]):
        raise RvUnrecognized("unquoted variable value could be split or expanded")
    suffix = "".join(text for _, text in rest)
    if suffix and (not suffix.startswith("/") or not rv_value_ok(suffix)):
        raise RvUnrecognized("variable target suffix is not a plain path")
    return values[name] + suffix


def rv_pipe_marked(segs, k):
    """True when another stage of segment k's pipeline is unlisted or unsafe."""
    lo = hi = k
    while lo > 0 and segs[lo - 1].sep == "|":
        lo -= 1
    while segs[hi].sep == "|":
        hi += 1
    return any(rv_marks(segs[j]) for j in range(lo, hi + 1) if j != k)


def rv_check(segs):
    """Apply the segment grammar; return (values, targets) where targets holds
    (word, literal) for each variable target."""
    values, targets = {}, []
    seen_command = marked = False
    for k, seg in enumerate(segs):
        body = rv_assign_body(seg)
        if body is not None:
            if seen_command or seg.redirects or seg.sep not in (";", "\n", "&&", None):
                raise RvUnrecognized("assignment segment out of place")
            for word in body:
                rv_record(word, values)
            continue
        seen_command = True
        rv_check_command(seg)
        for word in seg.redirects:
            if word is not None and "$" in word.raw:
                if marked or rv_pipe_marked(segs, k):
                    raise RvUnrecognized("variable target after an unsafe command")
                targets.append((word, rv_target_path(word, values)))
        marked = marked or rv_marks(seg)
    return values, targets


def rv_bad_path(p):
    return p in ("/proc", "/dev/fd") or p.startswith(("/proc/", "/dev/fd/", "/dev/std"))


def rv_resolve(path):
    """Return the absolute path with every symlink followed, or None on doubt."""
    if not path.startswith("/"):
        return None
    todo = [c for c in path.split("/") if c not in ("", ".")]
    resolved, links = [], 0
    while todo:
        comp = todo.pop(0)
        if comp == "..":
            return None
        cand = "/" + "/".join(resolved + [comp])
        if rv_bad_path(cand):
            return None
        try:
            mode = os.lstat(cand).st_mode
        except (FileNotFoundError, NotADirectoryError):
            mode = 0
        if stat.S_ISLNK(mode):
            links += 1
            if links > 40:
                return None
            target = os.readlink(cand)
            if target.startswith("/"):
                resolved = []
            todo = [c for c in target.split("/") if c not in ("", ".")] + todo
        else:
            resolved.append(comp)
    final = "/" + "/".join(resolved)
    return None if rv_bad_path(final) else final


def rv_repo_or_doubt(final):
    """True when the path or any ancestor is a repository marker."""
    comps = [c for c in final.split("/") if c]
    for k in range(len(comps) + 1):
        d = "/" + "/".join(comps[:k])
        if os.path.lexists(os.path.join(d, ".git")) or os.path.basename(d) == ".git":
            return True
        if (os.path.isfile(os.path.join(d, "HEAD"))
                and os.path.isdir(os.path.join(d, "objects"))
                and os.path.isdir(os.path.join(d, "refs"))):
            return True
    return False


def rv_hard_linked(final):
    try:
        st = os.lstat(final)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return stat.S_ISREG(st.st_mode) and st.st_nlink > 1


def rv_outside_every_repo(path):
    try:
        final = rv_resolve(path)
        if final is None or rv_repo_or_doubt(final) or rv_hard_linked(final):
            return False
        return True
    except Exception:  # noqa: BLE001 - any doubt means the path is not outside
        return False


def resolve_variable_targets(command, cwd):
    """Return the command forms to judge; the scanner denies if any is denied.

    A cleared redirect is an outside-repository variable redirect: its
    descriptor digits if any, its operator and its target word. Form 1 is the
    command with each cleared redirect removed, one space left in its place.
    Form 2 is the command with each cleared target word replaced by its value
    and suffix in single quotes (not joined with cwd), then every other $NAME
    and ${NAME} of an assigned name replaced by its value as plain text, also
    inside quotes, so a nested shell string is covered. With no cleared
    redirect, or on any unrecognized form, the result is the command alone.
    """
    try:
        values, targets = rv_check(rv_scan(command))
        cleared = [(w, lit) for w, lit in targets
                   if rv_outside_every_repo(
                       lit if os.path.isabs(lit) else os.path.join(cwd, lit))]
    except Exception:  # noqa: BLE001 - unrecognized or defect: leave it alone
        return [command]
    if not cleared:
        return [command]
    trimmed = written = command
    for word, lit in sorted(cleared, key=lambda t: t[0].start, reverse=True):
        trimmed = trimmed[:word.cut] + " " + trimmed[word.end:]
        written = written[:word.start] + "'" + lit + "'" + written[word.end:]
    names = "|".join(re.escape(name) for name in values)
    ref = re.compile(r"\$\{(%s)\}|\$(%s)(?![A-Za-z0-9_])" % (names, names))
    written = ref.sub(lambda m: values[m.group(1) or m.group(2)], written)
    return [trimmed, written]


def main():
    command = os.environ.get("SWG_COMMAND", "")
    cwd = os.environ.get("SWG_CWD", "")
    if not os.path.isabs(cwd):
        print("shell-write-guard: could not parse the command safely "
              "(unresolvable working directory); simplify the command or "
              "use the Write tool.")
        return
    try:
        for form in resolve_variable_targets(command, cwd):
            tokenize_and_scan(form, cwd, cwd)
    except DenyFound as exc:
        print(exc.reason)
    except ParseError as exc:
        print("shell-write-guard: could not parse the command safely (%s); "
              "simplify the command or use the Write tool." % str(exc))
    except Exception as exc:  # noqa: BLE001 - deny on any scanner defect
        print("shell-write-guard: scanner error (%s: %s); simplify the "
              "command or use the Write tool." % (type(exc).__name__, exc))


main()
PY
)"

[[ -z "$REASON" ]] && exit 0

jq -cn \
  --arg reason "$REASON" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse", permissionDecision:"deny", permissionDecisionReason:$reason}}'

exit 0
