"""Read Bash command text into simple commands for the bash_command grader.

Read: separators and newlines, quotes and escapes, comments, subshells, groups, keywords,
for, case, [[ ]], function definitions, arithmetic, $(...), backticks, <(...), >(...),
here documents and here strings (their bodies only for shells or unquoted delimiters),
bash/sh/zsh/dash -c scripts, eval, env -S, and the usual wrappers (env, sudo, timeout,
xargs and others). The writes of a command are its redirects and the file operands of
tee, sed -i, perl -i, cp, install, ln, mv, rm, touch, truncate and dd; relative paths are
joined to the folder of earlier cd commands.

Not read: variables are not expanded and keep their text; aliases and function calls are
not expanded; script files run by a shell or by source are not opened; the code of
python -c; commands run by ssh, find -exec, flock, ionice or git aliases; brace and glob
expansion. Not seen as writes: git apply, checkout, restore, mv and rm, patch, awk -i
inplace, sed's w command, curl -o, sort -o, mkdir, and writes made by a Python here
document or by a script.
"""

import string
from dataclasses import dataclass

MAX_DEPTH = 30
_CD_LIMIT = 4096
_IDENT_START = frozenset(string.ascii_letters + "_")
_IDENT = frozenset(string.ascii_letters + string.digits + "_")
_BLANKS = " \t"
_WORD_STOP = frozenset(";&|()<>")
_PLAIN_STOP = frozenset(" \t\n;&|()<>'\"\\$`#")
_QUOTE_OR_EXPAND = frozenset("'\"\\$`")
_DROP_KEYWORDS = frozenset((
    "then", "elif", "else", "fi", "if", "while", "until", "do", "done", "!",
))
_SHELLS = frozenset(("bash", "sh", "zsh", "dash"))
_REDIRECT_OPS = ("&>>", "&>", "<<<", "<<-", "<<", ">>", ">|", ">&", "<&", "<>", "<", ">")
_WRITE_OPS = frozenset((">", ">>", ">|", "&>", "&>>", "<>"))
_DEV_PATHS = frozenset(("/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty"))
_NO_VALUES = frozenset()
_TRUNCATE_VALUES = frozenset(("-s", "--size", "-r", "--reference"))
_CLOSER_NAMES = {")": "(", "}": "{", "case": "case"}
_ANSI = {
    "a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r",
    "t": "\t", "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?",
}
_WRAPPER_VALUES = {
    "env": frozenset(("-u", "-C", "--unset", "--chdir")),
    "sudo": frozenset((
        "-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-U", "-T", "--user", "--group",
        "--host", "--prompt", "--role", "--type", "--chdir", "--other-user", "--close-from",
    )),
    "doas": frozenset(("-u", "-C")),
    "timeout": frozenset(("-s", "--signal", "-k", "--kill-after")),
    "exec": frozenset(("-a",)),
    "nice": frozenset(("-n", "--adjustment")),
    "time": frozenset(("-f", "--format", "-o", "--output")),
    "stdbuf": frozenset(("-i", "-o", "-e", "--input", "--output", "--error")),
    "xargs": frozenset((
        "-I", "-n", "-P", "-L", "-d", "-s", "-a", "-E", "--arg-file", "--delimiter",
        "--max-args", "--max-procs", "--max-lines", "--max-chars",
    )),
}
_WRAPPERS = frozenset(_WRAPPER_VALUES) | frozenset(("nohup", "builtin", "command", "setsid"))


@dataclass(frozen=True)
class Command:
    """One simple shell command: its argv and the paths it writes."""

    argv: tuple[str, ...]
    writes: tuple[str, ...]


class UnreadableCommand(ValueError):
    """Raised when command text cannot be read into simple commands."""


class _Deferred:
    """A command whose here document bodies are read at the next newline."""

    __slots__ = ("holder", "before", "after", "shell_body", "heredocs")

    def __init__(self, holder, after, shell_body, heredocs):
        self.holder = holder
        self.before = []
        self.after = after
        self.shell_body = shell_body
        self.heredocs = heredocs


def read_commands(text: str) -> list[Command]:
    """Return the simple commands of text in the order a shell would run them."""
    if not isinstance(text, str):
        raise UnreadableCommand("command text is not a string")
    return _Scanner(text, 0, "").read_all()


def _flatten(items):
    result = []
    for item in items:
        if isinstance(item, _Deferred):
            result.extend(item.before)
            result.extend(item.holder)
            result.extend(item.after)
        else:
            result.append(item)
    return result


def _match_table(text):
    """Index of the ')' that closes each '(' by bracket count, or -1; one pass."""
    match = [-1] * len(text)
    stack = []
    for j, ch in enumerate(text):
        if ch == "(":
            stack.append(j)
        elif ch == ")" and stack:
            match[stack.pop()] = j
    return match


def _base(word):
    return word.rsplit("/", 1)[-1]


def _is_assign(word):
    k = word.find("=")
    if k <= 0:
        return False
    name = word[:k]
    if name.endswith("+"):
        name = name[:-1]
    return bool(name) and name[0] in _IDENT_START and all(ch in _IDENT for ch in name)


def _strip_assignments(args):
    k = 0
    while k < len(args) and _is_assign(args[k]):
        k += 1
    return args[k:]


def _counted(path):
    return path not in _DEV_PATHS and not path.startswith("/dev/fd/")


def _operands(args, value_opts):
    """Non-option words; a value option takes the next word; words after -- are operands."""
    result = []
    k = 0
    ended = False
    while k < len(args):
        arg = args[k]
        k += 1
        if not ended and arg == "--":
            ended = True
        elif not ended and arg.startswith("-") and len(arg) > 1:
            if arg in value_opts:
                k += 1
        else:
            result.append(arg)
    return result


def _target_dir(args):
    for k, arg in enumerate(args):
        if arg == "--":
            break
        if arg in ("-t", "--target-directory") and k + 1 < len(args):
            return args[k + 1]
        if arg.startswith("--target-directory="):
            return arg.split("=", 1)[1]
    return None


def _inplace_writes(args):
    """Files that sed or perl edit in place (-i); -e or -f makes every operand a file."""
    inplace = False
    has_script_option = False
    operands = []
    k = 0
    ended = False
    while k < len(args):
        arg = args[k]
        k += 1
        if not ended and arg == "--":
            ended = True
        elif not ended and arg.startswith("--"):
            name = arg.split("=", 1)[0]
            if name == "--in-place":
                inplace = True
            elif name in ("--expression", "--file"):
                has_script_option = True
                if "=" not in arg:
                    k += 1
        elif not ended and arg.startswith("-") and len(arg) > 1:
            for j in range(1, len(arg)):
                ch = arg[j]
                if ch == "i":
                    inplace = True
                    break
                if ch in "ef":
                    has_script_option = True
                    if j == len(arg) - 1:
                        k += 1
                    break
        else:
            operands.append(arg)
    if not inplace:
        return []
    return operands if has_script_option else operands[1:]


def _command_writes(args):
    """Paths one command writes, before cwd joining (redirects are added by the caller)."""
    base = _base(args[0])
    rest = args[1:]
    if base == "tee":
        return _operands(rest, _NO_VALUES)
    if base in ("sed", "perl"):
        return _inplace_writes(rest)
    if base in ("cp", "install", "ln"):
        target = _target_dir(rest)
        if target is not None:
            return [target]
        return _operands(rest, _NO_VALUES)[-1:]
    if base in ("mv", "rm", "touch"):
        return _operands(rest, _NO_VALUES)
    if base == "truncate":
        return _operands(rest, _TRUNCATE_VALUES)
    if base == "dd":
        return [arg[3:] for arg in rest if arg.startswith("of=")]
    return []


def _shell_info(args):
    """For bash/sh/zsh/dash argv: (-c script or None, True when a here document body is code)."""
    has_c = False
    k = 1
    while k < len(args):
        arg = args[k]
        if arg in ("-o", "-O", "+o", "+O"):
            k += 2
        elif arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:]:
            has_c = True
            k += 1
        elif arg.startswith("-") or arg.startswith("+"):
            k += 1
        else:
            break
    if has_c:
        return (args[k] if k < len(args) else None), False
    return None, k >= len(args)


def _skip_wrapper(base, args):
    """Strip one wrapper's options.

    Return (rest, split): rest is None when the word is not a wrapper after all, and split
    is the text of env -S (or None).
    """
    if base == "command" and args[:1] and args[0] in ("-v", "-V"):
        return None, None
    values = _WRAPPER_VALUES.get(base, frozenset())
    split = None
    k = 0
    while k < len(args):
        arg = args[k]
        if arg == "--":
            k += 1
            break
        if arg.startswith("-") and len(arg) > 1:
            if base == "env" and arg in ("-S", "--split-string"):
                split = args[k + 1] if k + 1 < len(args) else ""
                k += 2
            elif base == "env" and arg.startswith("--split-string="):
                split = arg.split("=", 1)[1]
                k += 1
            elif base == "env" and arg.startswith("-S") and not arg.startswith("--"):
                split = arg[2:]
                k += 1
            else:
                # A value option takes the next word; "--name=value" and "-Xvalue" are one word.
                k += 2 if arg in values else 1
            continue
        if base == "env" and _is_assign(arg):
            k += 1
            continue
        break
    if base == "timeout" and k < len(args):
        k += 1
    return args[k:], split


def _unwrap(words):
    """Strip assignments and wrappers from the front of a command.

    Return (args, split_text): split_text is the text of env -S when one was given, and then
    args is empty.
    """
    args = list(words)
    while True:
        args = _strip_assignments(args)
        if not args or _base(args[0]) not in _WRAPPERS:
            return args, None
        rest, split = _skip_wrapper(_base(args[0]), args[1:])
        if rest is None:
            return args, None
        if split is not None:
            return [], split
        if not rest:
            return args, None
        args = rest


class _Scanner:
    """Forward-only reader over one text. Inner commands are appended to self.out first."""

    def __init__(self, text, depth, cwd):
        if depth > MAX_DEPTH:
            raise UnreadableCommand("nesting deeper than 30")
        self.t = text
        self.n = len(text)
        self.i = 0
        self.depth = depth
        self.cwd = cwd
        self.out = []
        self.pending = []
        self.match = _match_table(text)

    def read_all(self):
        self._read_list(None)
        if self.pending:
            raise UnreadableCommand("here document without end")
        return _flatten(self.out)

    def scan_substitutions(self):
        """Read only the $(...) and backtick parts of a text (unquoted here body, arithmetic)."""
        while self.i < self.n:
            ch = self.t[self.i]
            if ch == "\\":
                self.i += 2
            elif self.t.startswith("$(", self.i):
                self._dollar([])
            elif ch == "`":
                self._backtick([])
            else:
                self.i += 1
        return _flatten(self.out)

    def _enter(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise UnreadableCommand("nesting deeper than 30")

    def _exit(self):
        self.depth -= 1

    def _sub(self, text, subst_only=False):
        sub = _Scanner(text, self.depth + 1, self.cwd)
        if subst_only:
            return sub.scan_substitutions()
        return sub.read_all()

    def _blank_end(self, k):
        while k < self.n and self.t[k] in _BLANKS:
            k += 1
        return k

    def _skip_blanks(self):
        t, n = self.t, self.n
        i = self.i
        while i < n:
            ch = t[i]
            if ch in _BLANKS:
                i += 1
            elif ch == "\\" and t.startswith("\n", i + 1):
                i += 2
            else:
                break
        self.i = i

    def _skip_ws_nl(self):
        while True:
            self._skip_blanks()
            if self.i < self.n and self.t[self.i] == "\n":
                self.i += 1
                self._newline()
            else:
                return

    def _peek_plain(self):
        """The token at self.i when it is a plain word (no quotes, escapes or expansions)."""
        t, n = self.t, self.n
        j = self.i
        while j < n and t[j] not in _PLAIN_STOP:
            j += 1
        if j < n and t[j] in _QUOTE_OR_EXPAND:
            return ""
        return t[self.i:j]

    def _arith_close(self, k):
        """k is the second '(' of '((' or '$(('; index after the closing '))' or -1."""
        if k >= self.n:
            return -1
        j = self.match[k]
        if j < 0 or j + 1 >= self.n or self.t[j + 1] != ")":
            return -1
        return j + 2

    def _arith_body(self, start, end):
        self.out.extend(self._sub(self.t[start:end], True))

    def _newline(self):
        if not self.pending:
            return
        pending, self.pending = self.pending, []
        for item in pending:
            for delim, quoted, dash in item.heredocs:
                body = self._heredoc_body(delim, dash)
                if item.shell_body:
                    item.after.extend(self._sub(body))
                elif not quoted:
                    item.before.extend(self._sub(body, True))

    def _heredoc_body(self, delim, dash):
        t, n = self.t, self.n
        start = pos = self.i
        while True:
            if pos >= n:
                raise UnreadableCommand("here document without end")
            j = t.find("\n", pos)
            end = n if j < 0 else j
            line = t[pos:end]
            if dash:
                line = line.lstrip("\t")
            if line == delim:
                self.i = n if j < 0 else j + 1
                return t[start:pos]
            pos = n if j < 0 else j + 1

    def _read_list(self, closer):
        self._enter()
        try:
            self._list_body(closer)
        finally:
            self._exit()

    def _list_body(self, closer):
        t, n = self.t, self.n
        while True:
            self._skip_blanks()
            if self.i >= n:
                if closer is None:
                    return
                raise UnreadableCommand("unclosed " + _CLOSER_NAMES[closer])
            ch = t[self.i]
            nxt = t[self.i + 1:self.i + 2]
            if ch == "\n":
                self.i += 1
                self._newline()
            elif ch == ";":
                if t.startswith((";;", ";&"), self.i):
                    self.i += 3 if t.startswith(";;&", self.i) else 2
                    if closer == "case":
                        return
                else:
                    self.i += 1
            elif ch in "&|" and not (ch == "&" and nxt == ">"):
                self.i += 2 if t[self.i:self.i + 2] in ("&&", "||", "|&") else 1
            elif ch == "#":
                j = t.find("\n", self.i)
                self.i = n if j < 0 else j
            elif ch == ")":
                if closer == ")":
                    self.i += 1
                    return
                if closer == "case":
                    return
                raise UnreadableCommand("a ) with no open (")
            elif ch == "(":
                if t.startswith("((", self.i):
                    end = self._arith_close(self.i + 1)
                    if end != -1:
                        self._arith_body(self.i + 2, end - 2)
                        self.i = end
                        continue
                self.i += 1
                saved = self.cwd
                self._read_list(")")
                self.cwd = saved
            elif ch == "{" and nxt in (" ", "\t", "\n"):
                self.i += 1
                self._read_list("}")
            elif self._command_start(closer):
                return

    def _command_start(self, closer):
        """Handle a keyword or a simple command at command start; True when the list ends."""
        word = self._peek_plain()
        if word == "}" and closer == "}":
            self.i += 1
            return True
        if word == "esac" and closer == "case":
            return True
        if word in _DROP_KEYWORDS:
            self.i += len(word)
            return False
        if word == "time":
            self.i += len(word)
            self._skip_blanks()
            if self._peek_plain() == "-p":
                self.i += 2
            return False
        if word in ("for", "select"):
            self._for(len(word))
            return False
        if word == "case":
            self._case()
            return False
        if word == "[[":
            self._bracket()
            return False
        if word == "function":
            self.i += len(word)
            self._skip_blanks()
            if self._read_word() is None:
                raise UnreadableCommand("function without a name")
            self._skip_empty_parens()
            return False
        if word:
            end = self._empty_parens_end(self._blank_end(self.i + len(word)))
            if end != -1:
                self.i = end
                return False
        before = self.i
        self._simple()
        if self.i == before:
            raise UnreadableCommand("unexpected character")
        return False

    def _empty_parens_end(self, k):
        """Index after a '()' (blanks allowed inside) that starts at k, or -1."""
        if not self.t.startswith("(", k):
            return -1
        k2 = self._blank_end(k + 1)
        if self.t.startswith(")", k2):
            return k2 + 1
        return -1

    def _skip_empty_parens(self):
        end = self._empty_parens_end(self._blank_end(self.i))
        if end != -1:
            self.i = end

    def _for(self, wlen):
        t, n = self.t, self.n
        self.i += wlen
        self._skip_ws_nl()
        if t.startswith("((", self.i):
            end = self._arith_close(self.i + 1)
            if end == -1:
                raise UnreadableCommand("for (( without ))")
            self._arith_body(self.i + 2, end - 2)
            self.i = end
            return
        if self._read_word() is None:
            raise UnreadableCommand("for without a name")
        self._skip_ws_nl()
        if self._peek_plain() != "in":
            return
        self.i += 2
        while True:
            self._skip_blanks()
            if self.i >= n:
                return
            ch = t[self.i]
            if ch == "\n":
                self.i += 1
                self._newline()
                return
            if ch == ";":
                self.i += 1
                return
            if self._peek_plain() == "do":
                return
            if self._read_word() is None:
                return

    def _case(self):
        t, n = self.t, self.n
        self.i += len("case")
        self._skip_blanks()
        if self._read_word() is None:
            raise UnreadableCommand("case without a word")
        self._skip_ws_nl()
        if self._peek_plain() != "in":
            raise UnreadableCommand("case without in")
        self.i += 2
        while True:
            self._skip_ws_nl()
            if self.i >= n:
                raise UnreadableCommand("unclosed case")
            if self._peek_plain() == "esac":
                self.i += len("esac")
                return
            if t[self.i] == "(":
                self.i += 1
            while True:
                self._skip_blanks()
                if self._read_word() is None:
                    break
                self._skip_blanks()
                if t.startswith("|", self.i):
                    self.i += 1
                    continue
                break
            self._skip_blanks()
            if self.i < n and t[self.i] == ")":
                self.i += 1
            self._read_list("case")

    def _bracket(self):
        t, n = self.t, self.n
        self.i += 2
        words = ["[["]
        while True:
            self._skip_ws_nl()
            if self.i >= n:
                raise UnreadableCommand("open [[")
            if self._peek_plain() == "]]":
                self.i += 2
                words.append("]]")
                break
            word = self._read_word(True)
            if word is None:
                raise UnreadableCommand("[[ without ]]")
            words.append(word[0])
        self.out.append(Command(tuple(words), ()))

    def _redirect_start(self):
        t, n = self.t, self.n
        j = self.i
        while j < n and "0" <= t[j] <= "9":
            j += 1
        if j < n and t[j] in "<>" and not t.startswith(("<(", ">("), j):
            return True
        if j > self.i:
            return False
        return t.startswith("&>", self.i)

    def _redirect_target(self):
        self._skip_blanks()
        target = self._read_word()
        if target is None:
            raise UnreadableCommand("redirect without target")
        return target

    def _redirect(self, redir_writes, herestrings, heredocs):
        t, n = self.t, self.n
        j = self.i
        while j < n and "0" <= t[j] <= "9":
            j += 1
        op = next((o for o in _REDIRECT_OPS if t.startswith(o, j)), None)
        if op is None:
            raise UnreadableCommand("unreadable redirect")
        self.i = j + len(op)
        target = self._redirect_target()
        if op in ("<<", "<<-"):
            heredocs.append((target[0], target[1], op == "<<-"))
        elif op == "<<<":
            herestrings.append(target[0])
        elif op in _WRITE_OPS:
            redir_writes.append(target[0])
        elif op == ">&" and target[0] != "-" and not target[0].isdigit():
            redir_writes.append(target[0])

    def _simple(self):
        t, n = self.t, self.n
        words = []
        redir_writes = []
        herestrings = []
        heredocs = []
        had_redirect = False
        while True:
            self._skip_blanks()
            if self.i >= n:
                break
            ch = t[self.i]
            if ch in "\n;|)":
                break
            if ch == "&" and not t.startswith("&>", self.i):
                break
            if ch == "(":
                raise UnreadableCommand("unexpected (")
            if ch == "#":
                j = t.find("\n", self.i)
                self.i = n if j < 0 else j
                break
            if self._redirect_start():
                had_redirect = True
                self._redirect(redir_writes, herestrings, heredocs)
                continue
            before = self.i
            word = self._read_word()
            if word is None:
                if self.i == before:
                    break
                continue
            words.append(word[0])
        self._finish(words, redir_writes, herestrings, heredocs, had_redirect)

    def _finish(self, words, redir_writes, herestrings, heredocs, had_redirect):
        args, split_text = _unwrap(words)
        after, shell_body = self._inner_commands(args, split_text, herestrings)
        ws = self._write_paths(args, redir_writes)
        if args:
            holder = [Command(tuple(args), ws)]
        elif had_redirect:
            holder = [Command((), ws)]
        else:
            holder = []
        if heredocs:
            item = _Deferred(holder, after, shell_body, heredocs)
            self.out.append(item)
            self.pending.append(item)
        else:
            self.out.extend(holder)
            self.out.extend(after)

    def _inner_commands(self, args, split_text, herestrings):
        """Commands read from text the command runs: env -S, eval, shell -c, here strings.

        Return (commands, shell_body) where shell_body says a here document body is code.
        """
        after = []
        shell_body = False
        if split_text is not None:
            after.extend(self._sub(split_text))
        elif args:
            base = _base(args[0])
            if base == "eval":
                if len(args) > 1:
                    after.extend(self._sub(" ".join(args[1:])))
            elif base in _SHELLS:
                script, shell_body = _shell_info(args)
                if script is not None:
                    after.extend(self._sub(script))
                if shell_body:
                    for text in herestrings:
                        after.extend(self._sub(text))
        return after, shell_body

    def _write_paths(self, args, redir_writes):
        """Paths the command writes, cwd-joined; a cd among args moves the cwd for later commands."""
        ws = [self._resolve(path) for path in redir_writes]
        if args:
            ws.extend(self._resolve(path) for path in _command_writes(args))
            if _base(args[0]) == "cd":
                self._apply_cd(args[1:])
        return tuple(path for path in ws if path and _counted(path))

    def _resolve(self, path):
        if not path or not self.cwd or path[:1] in ("/", "~", "$"):
            return path
        return self.cwd + path

    def _apply_cd(self, args):
        k = 0
        while k < len(args) and args[k].startswith("-") and args[k] != "-":
            k += 1
        if k >= len(args) or args[k] == "-":
            self.cwd = ""
            return
        target = args[k]
        base = target if target[:1] in ("/", "~", "$") else self.cwd + target
        if not base.endswith("/"):
            base += "/"
        self.cwd = base[-_CD_LIMIT:]

    def _read_word(self, bracket=False):
        """Read one word; return (dequoted text, quoted flag) or None when no word starts here."""
        t, n = self.t, self.n
        start = self.i
        parts = []
        quoted = False
        while self.i < n:
            ch = t[self.i]
            nxt = t[self.i + 1:self.i + 2]
            if not bracket and ch in "<>" and nxt == "(":
                self._subst(parts)
                continue
            if ch in _BLANKS or ch == "\n":
                break
            if ch == "(" and not bracket and self._is_array_start(start):
                self._array(parts)
                continue
            if ch == ";" or (not bracket and ch in _WORD_STOP):
                break
            if ch == "\\":
                if nxt == "\n":
                    self.i += 2
                elif nxt == "":
                    parts.append("\\")
                    self.i += 1
                else:
                    parts.append(nxt)
                    quoted = True
                    self.i += 2
            elif ch == "'":
                j = t.find("'", self.i + 1)
                if j < 0:
                    raise UnreadableCommand("open single quote")
                parts.append(t[self.i + 1:j])
                quoted = True
                self.i = j + 1
            elif ch == '"':
                self._dquote(parts)
                quoted = True
            elif ch == "$":
                if nxt == "'":
                    self._ansi(parts)
                    quoted = True
                else:
                    self._dollar(parts)
            elif ch == "`":
                self._backtick(parts)
            else:
                parts.append(ch)
                self.i += 1
        if not parts and not quoted:
            return None
        return "".join(parts), quoted

    def _is_array_start(self, start):
        """True when the word so far (from start) is an assignment name and '='."""
        raw = self.t[start:self.i]
        return raw.endswith("=") and _is_assign(raw)

    def _array(self, parts):
        """a=( ... ) assignment: the elements are read as words and kept as text."""
        self.i += 1
        elems = []
        while True:
            self._skip_ws_nl()
            if self.i >= self.n:
                raise UnreadableCommand("open ( in assignment")
            if self.t[self.i] == ")":
                self.i += 1
                break
            word = self._read_word()
            if word is None:
                raise UnreadableCommand("unexpected character in array assignment")
            elems.append(word[0])
        parts.append("(" + " ".join(elems) + ")")

    def _subst(self, parts):
        """$(...) or <(...) or >(...): inner commands are emitted; the text is kept."""
        start = self.i
        self.i += 2
        saved = self.cwd
        self._read_list(")")
        self.cwd = saved
        parts.append(self.t[start:self.i])

    def _dollar(self, parts):
        t = self.t
        nxt = t[self.i + 1:self.i + 2]
        if nxt == "(":
            if t.startswith("((", self.i + 1):
                end = self._arith_close(self.i + 2)
                if end != -1:
                    self._arith_body(self.i + 3, end - 2)
                    parts.append(t[self.i:end])
                    self.i = end
                    return
            self._subst(parts)
        elif nxt == "{":
            self._param(parts)
        else:
            parts.append("$")
            self.i += 1

    def _param(self, parts):
        """${...} is kept as text; the $(...) and quoted parts inside are read."""
        self._enter()
        try:
            t, n = self.t, self.n
            start = self.i
            self.i += 2
            while True:
                if self.i >= n:
                    raise UnreadableCommand("open ${")
                ch = t[self.i]
                if ch == "}":
                    self.i += 1
                    break
                if ch == "\\":
                    self.i += 2
                elif ch == "'":
                    j = t.find("'", self.i + 1)
                    if j < 0:
                        raise UnreadableCommand("open single quote")
                    self.i = j + 1
                elif ch == '"':
                    self._dquote([])
                elif ch == "`":
                    self._backtick([])
                elif ch == "$":
                    self._dollar([])
                else:
                    self.i += 1
            parts.append(t[start:self.i])
        finally:
            self._exit()

    def _dquote(self, parts):
        self._enter()
        try:
            t, n = self.t, self.n
            self.i += 1
            while True:
                if self.i >= n:
                    raise UnreadableCommand("open double quote")
                ch = t[self.i]
                if ch == '"':
                    self.i += 1
                    return
                if ch == "\\":
                    nxt = t[self.i + 1:self.i + 2]
                    if nxt in ('"', "\\", "$", "`"):
                        parts.append(nxt)
                        self.i += 2
                    elif nxt == "\n":
                        self.i += 2
                    else:
                        parts.append("\\")
                        self.i += 1
                elif ch == "$":
                    self._dollar(parts)
                elif ch == "`":
                    self._backtick(parts)
                else:
                    parts.append(ch)
                    self.i += 1
        finally:
            self._exit()

    def _ansi(self, parts):
        """$'...' with its backslash escapes decoded."""
        t, n = self.t, self.n
        self.i += 2
        while True:
            if self.i >= n:
                raise UnreadableCommand("open $' quote")
            ch = t[self.i]
            if ch == "'":
                self.i += 1
                return
            if ch == "\\" and self.i + 1 < n:
                nxt = t[self.i + 1]
                parts.append(_ANSI.get(nxt, "\\" + nxt))
                self.i += 2
            else:
                parts.append(ch)
                self.i += 1

    def _backtick(self, parts):
        t, n = self.t, self.n
        start = self.i
        j = start + 1
        while True:
            if j >= n:
                raise UnreadableCommand("open backtick")
            ch = t[j]
            if ch == "\\":
                j += 2
            elif ch == "`":
                break
            else:
                j += 1
        self.out.extend(self._sub(t[start + 1:j].replace("\\`", "`")))
        parts.append(t[start:j + 1])
        self.i = j + 1
