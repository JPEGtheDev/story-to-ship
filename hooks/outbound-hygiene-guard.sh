#!/usr/bin/env bash
# PreToolUse hook (matcher Bash): outbound-hygiene-guard.sh
#
# Denies outbound git commit, gh pr create|edit|comment and gh issue
# create|comment|edit command text, or the body file such a command names, when
# it holds a non-ASCII byte, one of the three banned phrases, or the confidence
# phrase with no evidence on its line (case-insensitive, any whitespace run
# between the words, whole phrase only).
#
# Confidence evidence: the confidence phrase (I'm, then confident) is denied
# unless the line or lines it occupies (split on newline) hold evidence: a
# backtick span (backticks paired left to right on the line) whose content is
# not blank and does not contain the phrase, or a match of
# \.[A-Za-z][A-Za-z0-9]{0,9}:[0-9]. Every occurrence is checked. Evidence is
# computed once per line, so a long line with many occurrences stays linear.
#
# Scope of this hook: the command text, and for a target the file named by
# --body-file, --body-file=, -F or -F= in that target's own words. The command
# text is scanned first. Then each such file is read when it is a regular file
# (symlinks are not followed) of at most 1048576 bytes, and its bytes get the
# same checks as the command text. A relative path resolves against the
# payload cwd, or against the hook's cwd when the payload has none. The deny
# reason names the resolved path (the path as written when it is absolute or no
# cwd was given). A path that starts with ~, holds a $, or is a word whose text
# came from a command substitution ($( ), backticks or $(( ))) is skipped, and
# so is a missing, unreadable, oversized, symlink, directory or FIFO path. The lexer
# drops a substitution's text, so such a word is not the real path.
#
# Known gaps (not denied, exit 0): ANSI-C $'...' quoting; eval and bash -c
# strings; a bare (( ... )) arithmetic command (its << is read as a heredoc);
# a heredoc whose closing line is EOF) (the delimiter is matched only on its
# own line); a case pattern with an odd quote inside "$( )"; sudo --user;
# nice; xargs; X+=1 assignments; coproc; $((cmd) ) (read as arithmetic, so a
# command inside it is skipped); git --config-env and --attr-source; gh -Ro
# and gh -r with an attached value; exec -a; env -S 'git commit ...' (a
# split-string argument); a quoted or escaped digit word right before a
# redirection operator (timeout "5">log git commit ...) is read as a file
# descriptor and dropped, so a target after it is not seen; a quote nested
# inside a double-quoted parameter
# expansion such as "${y:-"it's"}" before a target makes the scan fail open;
# a {fd}> redirection before git;
# git commit --file (long form); --body-file - (stdin); a relative body-file
# path when the payload cwd and the hook cwd differ and the file exists only
# in a third place; a body file edited after the check (race);
# a target inside $( ) in an unquoted heredoc body; a target inside $(( ));
# false denies for process substitution <( ) used as an argument and for an
# array assignment a=(git commit ...); nesting deeper than the Python
# recursion limit; commands of tens of thousands of words (the 3 second
# timeout, fail open); forms outside the seven targets (git tag, gh pr merge,
# and so on); a command inside a shell function body
# (function f { git commit ...; }; f) is not seen at call time; env found by
# path (/usr/bin/env git commit): prefix words match by name, not by
# basename; a backtick comment before git commit, such as echo a `# note` ;
# git commit; gh pr new and gh issue new (aliases of create) are outside the
# seven targets; attached short flags (git commit -aF f, -sF f, -Ff, and
# gh pr create -Ff) are not read as body-file flags; `cd sub && git commit -F f`
# resolves the path against the payload cwd, not the cd target; `git commit
# -m -F f` reads f as a body file although git takes -F as the message; a
# payload cwd that holds a banned phrase appears in a file-hit reason; an
# unrelated backtick span on the same line counts as evidence for the
# confidence phrase; a URL with a port such as example.com:80 counts as
# evidence; a confidence phrase followed by a file.ext:line on its line counts
# as evidence; evidence on another line, unquoted output such as "12 passed",
# and a file without an extension such as Makefile:12 do not count, so such a
# line is denied; "I am confident" is not matched; a confidence phrase written
# with shell escaping around the apostrophe inside single quotes is not
# matched; a banned phrase quoted as the name of a rule is still denied; the
# phrase in backticks inside a double-quoted argument is a command
# substitution and is not seen; an escaped blank or empty backtick span (\` \`)
# inside a double-quoted message counts as evidence, because the backslash is
# not blank; a double-backtick span (``x``) is not read as a backtick span, so a
# line whose only backing is that span is denied.
#
# Fail-open list (exit 0, empty stdout): TTY stdin; empty stdin; malformed
# JSON, non-object JSON, or multi-object JSON stream; jq or python3 not on PATH;
# tool_name other than Bash; empty command;
# a shell form the scanner cannot parse (unterminated quote, heredoc or
# substitution), unless a target sits inside a nested substitution ($( ) or
# backticks), in which case that target is denied; a body file that is a symlink
# or not a readable regular file of at most 1048576 bytes, or whose path starts with ~,
# holds a $, or comes from a command substitution (that file alone is skipped);
# any python error or timeout.
#
# Command-position rule: a target (git commit, gh pr create|edit|comment,
# gh issue create|comment|edit) counts only at a command position. Prefix words
# sudo, env, command, time, timeout <arg>, nohup, exec, the shell keywords if,
# while, until, then, do, else, elif, !, {, NAME=value and a leading
# redirection such as 2>/dev/null are skipped. A command word whose basename
# is git or gh counts as git or gh. A target word that is only an argument,
# quoted text, a comment or heredoc body is not a target.
#
# Deny JSON: hookSpecificOutput with hookEventName PreToolUse,
# permissionDecision deny, and an ASCII reason that names the class and the
# source (the command, or the resolved body-file path) and never echoes the
# offending text. A body-file reason also says the file is read before the
# command runs, so its fix belongs in a separate command. Exit status is always
# 0.

# Guard against a TTY and bound the read with timeout, mirroring
# shell-write-guard.sh.
if [ -t 0 ]; then
  RAW=""
else
  RAW="$(timeout 2 cat 2>/dev/null || true)"
fi

[[ -z "$RAW" ]] && exit 0
command -v jq &>/dev/null || exit 0
command -v python3 &>/dev/null || exit 0

# Single jq gate: require a single JSON object with tool_name == "Bash" and a
# non-empty string tool_input.command; non-Bash, non-object, multi-object, or
# malformed payloads fail open before spawning python3.
printf '%s' "$RAW" | jq -se '
  length == 1
  and (.[0] | type) == "object"
  and .[0].tool_name == "Bash"
  and (.[0].tool_input | type) == "object"
  and (.[0].tool_input.command | type) == "string"
  and (.[0].tool_input.command | length) > 0
' >/dev/null 2>&1 || exit 0

read -r -d '' PROGRAM <<'PY' || true
import bisect
import json
import os
import re
import stat
import sys


class ParseError(Exception):
    pass


ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
SUDO_ARG = ("-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-T", "-U")
ENV_ARG = ("-u", "-C", "-S")
TIMEOUT_ARG = ("-s", "-k", "--signal", "--kill-after")
PREFIX_WORDS = ("if", "while", "until", "then", "do", "else", "elif",
                "!", "{", "nohup", "exec")


def _bytes(text):
    return text.encode("ascii")


class Word(str):
    # subst is True when the word's text came from a command substitution
    # (or arithmetic expansion). The lexer dropped or replaced that text, so
    # the word is not the real path. Equality and hashing stay those of str.
    subst = False


def derived(source, text):
    word = Word(text)
    word.subst = source.subst
    return word


SHOULD = _bytes("shou" + "ld")
WORK = _bytes("wo" + "rk")
THAT = _bytes("th" + "at")
DO = _bytes("do")
IT = _bytes("it")
GAP = rb"\s+"
EDGE = rb"(?<![A-Za-z0-9_])"
END = rb"(?![A-Za-z0-9_])"
PROBABLY = _bytes("prob" + "ably")
PASSES = _bytes("pass" + "es")
CONF_SUBJECT = _bytes("I'" + "m")
CONF_WORD = _bytes("conf" + "ident")
PHRASES = (
    re.compile(EDGE + SHOULD + GAP + WORK + END, re.I),
    re.compile(EDGE + THAT + GAP + SHOULD + GAP + DO + GAP + IT + END, re.I),
    re.compile(EDGE + PROBABLY + GAP + PASSES + END, re.I),
)
CONFIDENCE = re.compile(EDGE + CONF_SUBJECT + GAP + CONF_WORD + END, re.I)
FILE_LINE = re.compile(rb"\.[A-Za-z][A-Za-z0-9]{0,9}:[0-9]")


class Lexer:
    # close is the terminator of a nested substitution (")" or a backtick),
    # or None at top level. inner collects the segments of nested
    # substitutions, so a target found inside one is still seen when a later
    # parse error stops the outer scan.
    def __init__(self, text, pos=0, close=None):
        self.s = text
        self.i = pos
        self.close = close
        self.depth = 0
        self.segs = [[]]
        self.inner = []
        self.word = None
        self.subst = False
        self.heredocs = []
        self.redir = False

    def add(self, chunk):
        if self.word is None:
            self.word = []
        self.word.append(chunk)

    def flush(self):
        if self.word is None:
            return
        value = Word("".join(self.word))
        value.subst = self.subst
        self.word = None
        self.subst = False
        if self.redir:
            self.redir = False
        else:
            self.segs[-1].append(value)

    def sep(self):
        self.flush()
        self.redir = False
        self.segs.append([])

    def redirect(self):
        # A word of only digits right before < or > is a file descriptor.
        if self.word is not None and "".join(self.word).isdigit():
            self.word = None
        self.flush()

    def newline(self):
        self.sep()
        s = self.s
        for delim, strip in self.heredocs:
            while True:
                if self.i >= len(s):
                    raise ParseError("unterminated heredoc")
                eol = s.find("\n", self.i)
                end = len(s) if eol < 0 else eol
                line = s[self.i:end]
                self.i = len(s) if eol < 0 else eol + 1
                if (line.lstrip("\t") if strip else line) == delim:
                    break
        self.heredocs = []

    def read_delim(self):
        s = self.s
        n = len(s)
        chars = []
        while self.i < n and s[self.i] in " \t":
            self.i += 1
        while self.i < n and s[self.i] not in " \t\n;&|()<>":
            c = s[self.i]
            if c in "'\"":
                end = s.find(c, self.i + 1)
                if end < 0:
                    raise ParseError("unterminated quote")
                chars.append(s[self.i + 1:end])
                self.i = end + 1
            elif c == "\\" and self.i + 1 < n:
                chars.append(s[self.i + 1])
                self.i += 2
            else:
                chars.append(c)
                self.i += 1
        if not chars:
            raise ParseError("empty heredoc delimiter")
        return "".join(chars)

    def skip_arith(self, i):
        # i is the index of the dollar sign of a $(( arithmetic expansion.
        # Its body is skipped, so << in it is not a heredoc.
        s = self.s
        depth = 0
        for j in range(i + 1, len(s)):
            if s[j] == "(":
                depth += 1
            elif s[j] == ")":
                depth -= 1
                if depth == 0:
                    return j + 1
        raise ParseError("unterminated arithmetic")

    def nested(self, start, close):
        child = Lexer(self.s, start, close)
        try:
            child.run()
        finally:
            self.inner.extend(child.all_segments())
        return child.i

    def all_segments(self):
        self.flush()
        return self.segs + self.inner

    def double_quoted(self):
        s = self.s
        n = len(s)
        i = self.i + 1
        chunks = []
        while True:
            if i >= n:
                raise ParseError("unterminated double quote")
            c = s[i]
            if c == '"':
                break
            if c == "\\" and i + 1 < n and s[i + 1] in '"\\$`':
                chunks.append(s[i + 1])
                i += 2
            elif c == "\\" and i + 1 < n and s[i + 1] == "\n":
                i += 2
            elif s.startswith("$((", i):
                i = self.skip_arith(i)
                self.subst = True
            elif s.startswith("$(", i):
                i = self.nested(i + 2, ")")
                self.subst = True
            elif c == "`":
                i = self.nested(i + 1, "`")
                self.subst = True
            else:
                chunks.append(c)
                i += 1
        self.add("".join(chunks))
        self.i = i + 1

    def run(self):
        s = self.s
        n = len(s)
        while self.i < n:
            c = s[self.i]
            nxt = s[self.i + 1] if self.i + 1 < n else ""
            if c == self.close and self.depth == 0:
                self.flush()
                self.i += 1
                if self.heredocs:
                    raise ParseError("unterminated heredoc")
                return self.segs
            if c == "'":
                end = s.find("'", self.i + 1)
                if end < 0:
                    raise ParseError("unterminated single quote")
                self.add(s[self.i + 1:end])
                self.i = end + 1
            elif c == '"':
                self.double_quoted()
            elif c == "\\":
                if nxt != "\n":
                    self.add(nxt)
                self.i += 2
            elif c in " \t":
                self.flush()
                self.i += 1
            elif c == "\n":
                self.i += 1
                self.newline()
            elif c == "#" and self.word is None:
                end = s.find("\n", self.i)
                self.i = n if end < 0 else end
            elif c == "<" and s.startswith("<<<", self.i):
                self.redirect()
                self.redir = True
                self.i += 3
            elif c == "<" and nxt == "<":
                strip = s.startswith("<<-", self.i)
                self.redirect()
                self.i += 3 if strip else 2
                self.heredocs.append((self.read_delim(), strip))
            elif c in "<>":
                self.redirect()
                self.redir = True
                self.i += 1
                while self.i < n and s[self.i] in "&|>":
                    self.i += 1
            elif s.startswith("$((", self.i):
                self.i = self.skip_arith(self.i)
                self.add("x")
                self.subst = True
            elif c == "$" and nxt == "(":
                self.i = self.nested(self.i + 2, ")")
                self.add("x")
                self.subst = True
            elif c == "`":
                self.i = self.nested(self.i + 1, "`")
                self.add("x")
                self.subst = True
            elif c == "&" and nxt == ">":
                self.flush()
                self.redir = True
                self.i += 2
                while self.i < n and s[self.i] in "&|>":
                    self.i += 1
            elif c in ";&|()":
                if c == "(":
                    self.depth += 1
                elif c == ")" and self.depth:
                    self.depth -= 1
                self.sep()
                self.i += 1
            else:
                self.add(c)
                self.i += 1
        self.flush()
        if self.close is not None:
            raise ParseError("unterminated substitution")
        if self.heredocs:
            raise ParseError("unterminated heredoc")
        return self.segs


def skip_opts(words, arg_opts):
    while words and words[0].startswith("-"):
        opt = words[0]
        words = words[1:]
        if opt in arg_opts and words:
            words = words[1:]
    return words


def drop_prefix(words):
    while words:
        head = words[0]
        if ASSIGN.match(head) or head in PREFIX_WORDS:
            words = words[1:]
        elif head == "sudo":
            words = skip_opts(words[1:], SUDO_ARG)
        elif head == "env":
            words = skip_opts(words[1:], ENV_ARG)
        elif head in ("command", "time"):
            words = skip_opts(words[1:], ())
        elif head == "timeout":
            words = skip_opts(words[1:], TIMEOUT_ARG)[1:]
        else:
            break
    return words


GIT_NOVALUE = ("--no-pager", "-p", "-P", "--paginate", "--bare",
               "--no-replace-objects", "--literal-pathspecs",
               "--no-literal-pathspecs", "--glob-pathspecs",
               "--noglob-pathspecs", "--icase-pathspecs",
               "--no-optional-locks", "--no-advice", "--exec-path")


def git_target(words):
    j = 1
    while j < len(words):
        t = words[j]
        if t in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
            j += 2
        elif t in GIT_NOVALUE or t.startswith(
                ("--git-dir=", "--work-tree=", "--namespace=",
                 "--exec-path=")):
            j += 1
        else:
            break
    return j < len(words) and words[j] == "commit"


def skip_repo(words, j):
    while j < len(words):
        t = words[j]
        if t in ("-R", "--repo"):
            j += 2
        elif t.startswith("--repo="):
            j += 1
        else:
            break
    return j


def gh_target(words):
    j = skip_repo(words, 1)
    if j >= len(words):
        return False
    sub = words[j]
    j = skip_repo(words, j + 1)
    if j >= len(words):
        return False
    verb = words[j]
    if sub == "pr":
        return verb in ("create", "edit", "comment")
    if sub == "issue":
        return verb in ("create", "comment", "edit")
    return False


def is_target(words):
    words = drop_prefix(words)
    if not words:
        return False
    name = words[0].rsplit("/", 1)[-1]
    if name == "git":
        return git_target(words)
    if name == "gh":
        return gh_target(words)
    return False


def line_backed(line):
    # True when the line holds a backtick span with non-blank content that
    # lacks the confidence phrase, or a file.ext:line hit.
    pieces = line.split(b"`")
    for k in range(1, len(pieces) - 1, 2):
        content = pieces[k]
        if content.strip() and not CONFIDENCE.search(content):
            return True
    return FILE_LINE.search(line) is not None


def unbacked_confidence(data):
    # Each occurrence must be backed by evidence on the lines it occupies.
    # The per-line evidence is computed once for the whole body.
    if CONFIDENCE.search(data) is None:
        return False
    lines = data.split(b"\n")
    backed = [line_backed(line) for line in lines]
    starts = []
    offset = 0
    for line in lines:
        starts.append(offset)
        offset += len(line) + 1
    for match in CONFIDENCE.finditer(data):
        first = bisect.bisect_right(starts, match.start()) - 1
        last = bisect.bisect_right(starts, match.end() - 1) - 1
        if not any(backed[first:last + 1]):
            return True
    return False


def classify(data):
    if re.search(rb"[\x80-\xff]", data):
        return "non-ASCII byte"
    for pattern in PHRASES:
        if pattern.search(data):
            return "banned phrase"
    if unbacked_confidence(data):
        return "unbacked confidence phrase"
    return None


def a_or_an(reason):
    return ("an " if reason[0] in "aeiou" else "a ") + reason


def target_segments(data):
    text = data.decode("utf-8", "surrogateescape")
    lexer = Lexer(text)
    try:
        lexer.run()
        return [seg for seg in lexer.all_segments() if is_target(seg)]
    except ParseError:
        # After a parse error only a target inside a nested substitution
        # counts; a target at top level keeps the fail-open rule.
        return [seg for seg in lexer.inner if is_target(seg)]


BODY_LIMIT = 1048576
BODY_FLAGS = ("--body-file", "-F")


def body_paths(words):
    paths = []
    j = 0
    while j < len(words):
        word = words[j]
        if word in BODY_FLAGS:
            if j + 1 < len(words):
                paths.append(words[j + 1])
            j += 2
            continue
        for flag in BODY_FLAGS:
            if word.startswith(flag + "="):
                paths.append(derived(word, word[len(flag) + 1:]))
        j += 1
    return paths


def display(path):
    # ASCII form of the path: every byte above 0x7E or below 0x20 is "?".
    raw = path.encode("utf-8", "surrogateescape")
    return "".join(chr(b) if 0x20 <= b <= 0x7E else "?" for b in raw)


def body_reason(path, cwd):
    if path.subst or path.startswith("~") or "$" in path:
        return None
    # os.path.join keeps an absolute path as it is and resolves a relative
    # one against cwd; an empty cwd leaves it relative to the process cwd.
    target = os.path.join(cwd, path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(target, flags)
    except (OSError, ValueError):
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > BODY_LIMIT:
            return None
        with os.fdopen(fd, "rb") as handle:
            fd = None
            data = handle.read(BODY_LIMIT + 1)
    except (OSError, ValueError):
        return None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
    if len(data) > BODY_LIMIT:
        return None
    return classify(data)


def scan_bodies(targets, cwd):
    for seg in targets:
        for path in body_paths(seg):
            reason = body_reason(path, cwd)
            if reason:
                return reason, display(os.path.join(cwd, path))
    return None, None


try:
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "surrogateescape"))
except (ValueError, UnicodeDecodeError):
    sys.exit(0)
if not isinstance(payload, dict) or payload.get("tool_name") != "Bash":
    sys.exit(0)
tool_input = payload.get("tool_input")
if not isinstance(tool_input, dict):
    sys.exit(0)
cmd = tool_input.get("command")
if not isinstance(cmd, str) or not cmd:
    sys.exit(0)
cwd_val = payload.get("cwd")
cwd = cwd_val if isinstance(cwd_val, str) else ""
try:
    data = cmd.encode("utf-8", "surrogateescape")
except UnicodeEncodeError:
    sys.exit(0)
targets = target_segments(data)
text = None
if targets:
    reason = classify(data)
    if reason:
        text = ("outbound command text holds " + a_or_an(reason)
                + " (source: command)")
    else:
        reason, path = scan_bodies(targets, cwd)
        if reason:
            text = ("outbound body file holds " + a_or_an(reason)
                    + " (source: body file " + path + "); the file is read"
                    " before the command runs, so fix it in a separate"
                    " command first")
if text:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": text,
    }}))
PY

OUT="$(printf '%s' "$RAW" | timeout 3 python3 -I -c "$PROGRAM" 2>/dev/null)" || exit 0
[[ -n "$OUT" ]] && printf '%s\n' "$OUT"
exit 0
