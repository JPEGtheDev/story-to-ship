#!/usr/bin/env bash
# PreToolUse hook (matcher Bash): outbound-hygiene-guard.sh
#
# Denies outbound git commit, gh pr create|edit|comment and gh issue
# create|comment command text when it holds a non-ASCII byte or one of the
# two banned confidence phrases (case-insensitive, any whitespace run between
# the words, whole phrase only).
#
# Scope of this hook: the command text only. A --body-file or -F file is not
# read yet (a later change adds the body-file scan).
#
# Known gaps (not denied, exit 0): ANSI-C $'...' quoting; a target inside a
# double-quoted command substitution or inside backticks; forms outside the
# six targets (git tag, gh pr merge, gh issue edit, and so on).
#
# Fail-open list (exit 0, empty stdout): TTY stdin; empty stdin; malformed
# JSON; jq or python3 not on PATH; tool_name other than Bash; empty command;
# a shell form the scanner cannot parse (unterminated quote or heredoc); any
# python error or timeout.
#
# Command-position rule: a target (git commit, gh pr create|edit|comment,
# gh issue create|comment) counts only at a command position. Prefix words
# sudo, env, command, timeout <arg> and NAME=value are skipped. A target word
# that is only an argument, quoted text, a comment or heredoc body is not a
# target.
#
# Deny JSON: hookSpecificOutput with hookEventName PreToolUse,
# permissionDecision deny, and an ASCII reason that names the class and the
# source and never echoes the offending text. Exit status is always 0.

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
printf '%s' "$RAW" | jq empty 2>/dev/null || exit 0

TOOL="$(printf '%s' "$RAW" | jq -r '.tool_name // empty' 2>/dev/null)"
[[ "$TOOL" == "Bash" ]] || exit 0

CMD="$(printf '%s' "$RAW" | jq -r '.tool_input.command // empty' 2>/dev/null)"
[[ -z "$CMD" ]] && exit 0

read -r -d '' PROGRAM <<'PY' || true
import json
import re
import sys


class ParseError(Exception):
    pass


ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
SUDO_ARG = ("-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-T", "-U")
ENV_ARG = ("-u", "-C", "-S")
TIMEOUT_ARG = ("-s", "-k", "--signal", "--kill-after")


def _bytes(text):
    return text.encode("ascii")


SHOULD = _bytes("shou" + "ld")
WORK = _bytes("wo" + "rk")
THAT = _bytes("th" + "at")
DO = _bytes("do")
IT = _bytes("it")
GAP = rb"\s+"
EDGE = rb"(?<![A-Za-z0-9_])"
END = rb"(?![A-Za-z0-9_])"
PHRASES = (
    re.compile(EDGE + SHOULD + GAP + WORK + END, re.I),
    re.compile(EDGE + THAT + GAP + SHOULD + GAP + DO + GAP + IT + END, re.I),
)


class Lexer:
    def __init__(self, text):
        self.s = text
        self.i = 0
        self.segs = [[]]
        self.word = None
        self.heredocs = []
        self.redir = False

    def add(self, chunk):
        if self.word is None:
            self.word = []
        self.word.append(chunk)

    def flush(self):
        if self.word is None:
            return
        value = "".join(self.word)
        self.word = None
        if self.redir:
            self.redir = False
        else:
            self.segs[-1].append(value)

    def sep(self):
        self.flush()
        self.redir = False
        self.segs.append([])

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
                self.flush()
                self.redir = True
                self.i += 3
            elif c == "<" and nxt == "<":
                strip = s.startswith("<<-", self.i)
                self.flush()
                self.i += 3 if strip else 2
                self.heredocs.append((self.read_delim(), strip))
            elif c in "<>":
                self.flush()
                self.redir = True
                self.i += 1
                while self.i < n and s[self.i] in "&|>":
                    self.i += 1
            elif c in ";&|()`":
                self.sep()
                self.i += 1
            elif c == "$" and nxt == "(":
                self.sep()
                self.i += 2
            else:
                self.add(c)
                self.i += 1
        self.flush()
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
        if ASSIGN.match(head):
            words = words[1:]
        elif head == "sudo":
            words = skip_opts(words[1:], SUDO_ARG)
        elif head == "env":
            words = skip_opts(words[1:], ENV_ARG)
        elif head == "command":
            words = skip_opts(words[1:], ())
        elif head == "timeout":
            words = skip_opts(words[1:], TIMEOUT_ARG)[1:]
        else:
            break
    return words


def git_target(words):
    j = 1
    while j < len(words):
        t = words[j]
        if t in ("-C", "-c"):
            j += 2
        elif t in ("--no-pager", "-p") or t.startswith(("--git-dir=", "--work-tree=")):
            j += 1
        else:
            break
    return j < len(words) and words[j] == "commit"


def gh_target(words):
    j = 1
    while j < len(words):
        t = words[j]
        if t in ("-R", "--repo"):
            j += 2
        elif t.startswith("--repo="):
            j += 1
        else:
            break
    if j + 1 >= len(words):
        return False
    sub, verb = words[j], words[j + 1]
    if sub == "pr":
        return verb in ("create", "edit", "comment")
    if sub == "issue":
        return verb in ("create", "comment")
    return False


def is_target(words):
    words = drop_prefix(words)
    if not words:
        return False
    if words[0] == "git":
        return git_target(words)
    if words[0] == "gh":
        return gh_target(words)
    return False


def violation(data):
    text = data.decode("utf-8", "surrogateescape")
    segs = Lexer(text).run()
    if not any(is_target(seg) for seg in segs):
        return None
    if re.search(rb"[\x80-\xff]", data):
        return "non-ASCII byte"
    for pattern in PHRASES:
        if pattern.search(data):
            return "banned phrase"
    return None


reason = violation(sys.stdin.buffer.read())
if reason:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "outbound command text holds a " + reason + " (source: command)",
    }}))
PY

OUT="$(printf '%s' "$CMD" | timeout 3 python3 -I -c "$PROGRAM" 2>/dev/null)" || exit 0
[[ -n "$OUT" ]] && printf '%s\n' "$OUT"
exit 0
