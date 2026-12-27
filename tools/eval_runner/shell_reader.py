"""Read Bash command text into simple commands for the bash_command grader.

Read: separators and newlines, quotes and escapes, comments, subshells, groups, keywords,
for, case, [[ ]], function definitions, arithmetic, $(...), backticks, <(...), >(...),
here documents and here strings (their bodies only for shells or unquoted delimiters),
bash/sh/zsh/dash -c scripts, eval, env -S, and the usual wrappers (env, sudo, timeout,
xargs and others). The writes of a command are its redirects and the file operands of
tee, sed -i, perl -i, cp, install, ln, mv, rm, touch, truncate and dd; relative paths are
joined to the folder of earlier cd commands. A >& target that is only one variable, such
as $fd, ${fd}, ${fds[1]} or $1, is a descriptor and not a write when it is bare or in plain
double quotes; quoted any other way or escaped, it is a write. In backticks and in an unquoted
here document that a shell runs, the outer shell removes the backslash before $, so an escaped
$ there is read as bare.

Not read: variables are not expanded and keep their text; aliases and function calls are
not expanded; script files run by a shell or by source are not opened; the code of
python -c; commands run by ssh, find -exec, flock, ionice or git aliases; brace and glob
expansion; commands in <(...) inside [[ ... ]]; escaped double quotes inside backticks,
which split a word. cd -, cd without a folder and pushd are not followed (after the first
two a relative path stays as written; pushd leaves the earlier folder), and a folder path
longer than _CD_LIMIT counts as unknown, as after cd -. Not seen as writes:
git apply, checkout, restore, mv and rm, patch, awk -i inplace, sed's w command, curl -o,
sort -o, mkdir, and writes made by a Python here document or by a script.
"""

import re
import string
from dataclasses import dataclass

MAX_DEPTH = 30
_CD_LIMIT = 4096
_INDEX_DIGITS = 9
_BLOCK_OPENERS = frozenset(("if", "while", "until"))
_IDENT_START = frozenset(string.ascii_letters + "_")
_IDENT = frozenset(string.ascii_letters + string.digits + "_")
_BLANKS = " \t"
_WORD_STOP = frozenset(";&|()<>")
_PLAIN_STOP = frozenset(" \t\n;&|()<>'\"\\$`")
_PERL_ATTACHED = frozenset("MmIFdDx")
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
_WORD_BREAK = frozenset(" \t\n;&|()<>")
# A word without these, and not starting with "#", reads back as itself.
_REREAD_CHANGES = re.compile(r"""[ \t\n;&|()<>'"\\$`]|^#""")
_KEYWORD_WORDS = frozenset(("for", "select", "case", "function", "[["))
# First words that are not read as the start of a simple command.
_NOT_SIMPLE_START = _DROP_KEYWORDS | _KEYWORD_WORDS | frozenset(("time", "{"))
_TIME_VALUES = frozenset(("-f", "-o", "--format", "--output"))
_ENV_LETTERS = frozenset(("-S", "-u", "-C"))
_CP_VALUE_LETTERS = frozenset("S")
_INSTALL_VALUE_LETTERS = frozenset("gmoS")
_DESCRIPTOR_VAR = re.compile(
    r"\$(?:[A-Za-z_][A-Za-z0-9_]*|[0-9?$!#@*-])-?"
    r"|\$\{!?[A-Za-z0-9_]+(?:\[[^\]}]+\])?\}-?"
)


@dataclass(frozen=True)
class Command:
    """One simple shell command: its argv and the paths it writes."""

    argv: tuple[str, ...]
    writes: tuple[str, ...]


class UnreadableCommand(ValueError):
    """Raised when command text cannot be read into simple commands."""


class _Word(str):
    """A word's dequoted text (argv form); code is the text a second reading of it may see.

    bare is True when the source is the expansion itself: the word as typed, or the same inside
    one pair of plain double quotes. Bash expands any other form once more after quote removal.
    """

    def __new__(cls, value, code, lone_subst=False, bare=False):
        word = super().__new__(cls, value)
        word.code = code
        word.lone_subst = lone_subst
        word.bare = bare
        return word


def _code(word):
    return getattr(word, "code", word)


def _ansi_escape(text, i):
    """Decode the $'...' backslash escape at text[i]; return (text, characters consumed)."""
    nxt = text[i + 1]
    if nxt == "x":
        j = i + 2
        while j < len(text) and j < i + 4 and text[j] in string.hexdigits:
            j += 1
        if j > i + 2:
            return chr(int(text[i + 2:j], 16)), j - i
    elif nxt in "01234567":
        j = i + 1
        while j < len(text) and j < i + 4 and text[j] in "01234567":
            j += 1
        return chr(int(text[i + 1:j], 8)), j - i
    return _ANSI.get(nxt, "\\" + nxt), 2


class _Deferred:
    """A command whose here document bodies are read at the next newline."""

    __slots__ = ("holder", "before", "after", "shell_body", "heredocs", "cwd")

    def __init__(self, holder, after, shell_body, heredocs, cwd):
        self.holder = holder
        self.before = []
        self.after = after
        self.shell_body = shell_body
        self.heredocs = heredocs
        self.cwd = cwd


def read_commands(text: str) -> list[Command]:
    """Return the simple commands of text in the order a shell would run them."""
    if not isinstance(text, str):
        raise UnreadableCommand("command text is not a string")
    registry = []
    commands = _Scanner(text, 0, "", registry).read_all()
    return [
        Command(
            tuple(_unmask(word, registry) for word in command.argv),
            tuple(_unmask(path, registry) for path in command.writes),
        )
        for command in commands
    ]


def _unmask(text, registry):
    """Replace each substitution placeholder in text with the literal source it stands for."""
    if "\x00" not in text:
        return text
    out = []
    pos = 0
    while True:
        start = text.find("\x00", pos)
        if start < 0:
            break
        end = text.find("\x00", start + 1)
        if end < 0:
            break
        token = text[start + 1:end]
        if (len(token) <= _INDEX_DIGITS and token.isascii() and token.isdigit()
                and int(token) < len(registry)):
            out.append(text[pos:start])
            out.append(registry[int(token)])
            pos = end + 1
        else:
            out.append(text[pos:start + 1])
            pos = start + 1
    out.append(text[pos:])
    return "".join(out)


def _param_mode(mode, slash, ch, pos, body):
    """Track the part of a ${...} that ch is in: head, pattern, or plain (after :- and kin)."""
    if mode == "head":
        if pos > body and ch in "#%^,/":
            return "pattern", (pos if ch == "/" else -1)
        if ch in ":-=+?":
            return "plain", -1
    elif mode == "pattern" and slash >= 0 and ch == "/" and pos > slash + 1:
        return "plain", -1
    return mode, slash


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
    sub = name.find("[")
    if sub >= 0:
        if not name.endswith("]"):
            return False
        name = name[:sub]
    return bool(name) and name[0] in _IDENT_START and all(ch in _IDENT for ch in name)


def _join(folder, path):
    """Join a relative path to a folder; '.' segments are dropped, '..' is kept.

    folder is "", "./" or ends in "/" and has no "." segment, so only path is split.
    """
    if folder == "./":
        folder = ""
    parts = [part for part in path.split("/") if part != "."]
    return folder + "/".join(parts) if parts else folder[:-1]


def _counted(path):
    return path not in _DEV_PATHS and not path.startswith("/dev/fd/")


def _descriptor_target(word):
    """True when a >& target is a descriptor and not a file: '-', digits, or one variable alone.

    A variable alone is $name, ${name}, ${name[index]}, or $ plus one special character;
    each may end in '-' (move form). A lone $(...) or $((...)) is also no file. Such a variable
    or substitution counts only when it is bare or in plain double quotes; quoted any other way
    or escaped, it is a write.
    """
    if word == "-" or (word.isascii() and word.isdigit()):
        return True
    if not getattr(word, "bare", False):
        return False
    if getattr(word, "lone_subst", False):
        return True
    return _DESCRIPTOR_VAR.fullmatch(word) is not None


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


def _target_dir(args, value_letters):
    """The value of -t or --target-directory (attached, separate or in a cluster), or None.

    In a short cluster the letters after the first one that takes a value belong to that value.
    """
    k = 0
    while k < len(args):
        arg = args[k]
        k += 1
        if arg == "--":
            break
        if arg in ("-t", "--target-directory"):
            return args[k] if k < len(args) else None
        if arg.startswith("--target-directory="):
            return arg.split("=", 1)[1]
        if arg.startswith("-") and not arg.startswith("--") and len(arg) > 1:
            for j in range(1, len(arg)):
                if arg[j] == "t":
                    return arg[j + 1:] or (args[k] if k < len(args) else None)
                if arg[j] in value_letters:
                    break
    return None


def _inplace_writes(args, perl=False):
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
                if perl and ch in _PERL_ATTACHED:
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
        return _inplace_writes(rest, base == "perl")
    if base in ("cp", "install", "ln"):
        letters = _INSTALL_VALUE_LETTERS if base == "install" else _CP_VALUE_LETTERS
        target = _target_dir(rest, letters)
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
        if arg in ("-o", "-O", "+o", "+O", "--rcfile", "--init-file"):
            k += 2
        elif arg.startswith("-") and not arg.startswith("--"):
            body = arg[1:]
            has_c = has_c or "c" in body
            k += 2 if ("o" in body or "O" in body) else 1
        elif arg.startswith("-") or arg.startswith("+"):
            k += 1
        else:
            break
    if has_c:
        return (args[k] if k < len(args) else None), False
    return None, k >= len(args)


def _value_letter(arg, values):
    """Index of the first letter of a short option cluster that is a value option, or -1."""
    for j in range(1, len(arg)):
        if "-" + arg[j] in values:
            return j
    return -1


def _takes_next(arg, values):
    """True when a short option cluster ends in a value option, so the next word is its value."""
    j = _value_letter(arg, values)
    return j >= 0 and j == len(arg) - 1


def _split_words(first, words, k):
    """What env -S reads: the attached text (when any) and the words from k on, as code."""
    texts = [] if first is None else [first]
    texts.extend(_code(word) for word in words[k:])
    return texts


def _wrapper_end(base, words, k):
    """Index of the first word after one wrapper's options (and env's or sudo's VAR=val words).

    Return (index, split): index is None when the word is not a wrapper after all (command -v);
    split holds the words of env -S or --split-string, which takes the rest of them, else None.
    """
    values = _WRAPPER_VALUES.get(base, frozenset())
    n = len(words)
    while k < n:
        arg = words[k]
        if arg == "--":
            k += 1
            break
        if base == "env" and arg == "-":
            k += 1
        elif arg.startswith("-") and len(arg) > 1:
            if base == "command" and not arg.startswith("--") and ("v" in arg or "V" in arg):
                return None, None
            if base == "env" and arg.startswith("--split-string"):
                code = _code(arg)
                first = code.split("=", 1)[1] if "=" in code else None
                return n, _split_words(first, words, k + 1)
            if base == "env" and not arg.startswith("--"):
                code = _code(arg)
                j = _value_letter(code, _ENV_LETTERS)
                if j >= 0 and code[j] == "S":
                    return n, _split_words(code[j + 1:] or None, words, k + 1)
            if arg.startswith("--"):
                k += 2 if arg in values else 1
            else:
                k += 2 if _takes_next(arg, values) else 1
        elif base in ("env", "sudo") and _is_assign(arg):
            k += 1
        else:
            break
    if base == "timeout" and k < n:
        k += 1
    return k, None


def _unwrap(words):
    """Strip assignments and wrappers from the front of a command.

    Return (args, split_words): split_words is what env -S reads when one was given, and then
    args is empty. The words are walked by index and sliced once at the end.
    """
    k = 0
    n = len(words)
    while True:
        while k < n and _is_assign(words[k]):
            k += 1
        if k >= n or _base(words[k]) not in _WRAPPERS:
            return words[k:], None
        end, split = _wrapper_end(_base(words[k]), words, k + 1)
        if end is None:
            return words[k:], None
        if split is not None:
            return [], split
        if end >= n:
            return words[k:], None
        k = end


class _Scanner:
    """Forward-only reader over one text. Inner commands are appended to self.out first."""

    def __init__(self, text, depth, cwd, registry, dollar_escaped=False):
        if depth > MAX_DEPTH:
            raise UnreadableCommand("nesting deeper than 30")
        self.t = text
        self.n = len(text)
        self.i = 0
        self.depth = depth
        self.cwd = cwd
        # an outer shell removes the backslash before $ in this text (backticks, unquoted here body)
        self.dollar_escaped = dollar_escaped
        self.out = []
        self.pending = []
        self.blocks = []
        self.closed_cwd = None
        self.match = _match_table(text)
        self.registry = registry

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

    def _mask(self, raw):
        """Placeholder for a substitution the outer shell already runs: no quote, blank or shell character."""
        self.registry.append(_unmask(raw, self.registry))
        return "\x00" + str(len(self.registry) - 1) + "\x00"

    def _neutral(self, raw):
        """Code for a parameter or arithmetic piece: a placeholder when it runs a substitution."""
        if any(mark in raw for mark in ("$(", "`", "<(", ">(")):
            return self._mask(raw)
        return raw

    def _sub(self, text, subst_only=False, cwd=None, keep_cwd=False, escaped=False):
        dollar_escaped = self.dollar_escaped or escaped
        sub = _Scanner(
            text, self.depth + 1, self.cwd if cwd is None else cwd, self.registry, dollar_escaped
        )
        out = sub.scan_substitutions() if subst_only else sub.read_all()
        if keep_cwd:
            self.cwd = sub.cwd
        return out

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
            if self.i < self.n and self.t[self.i] == "#":
                j = self.t.find("\n", self.i)
                self.i = self.n if j < 0 else j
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
                    item.after.extend(self._sub(body, cwd=item.cwd, escaped=not quoted))
                elif not quoted:
                    item.before.extend(self._sub(body, True, cwd=item.cwd))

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
            # closed: folder where the block that just closed opened; for its trailing redirects.
            closed, self.closed_cwd = self.closed_cwd, None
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
                saved = self.cwd
                self._read_list("}")
                self.closed_cwd = saved
            elif self._command_start(closer, closed):
                return

    def _close_block(self):
        return self.blocks.pop() if self.blocks else None

    def _command_start(self, closer, closed):
        """Handle a keyword or a simple command at command start; True when the list ends."""
        word = self._peek_plain()
        if word == "}" and closer == "}":
            self.i += 1
            return True
        if word == "esac" and closer == "case":
            return True
        if word in _BLOCK_OPENERS:
            self.blocks.append(self.cwd)
        if word in _DROP_KEYWORDS:
            self.i += len(word)
            if word in ("fi", "done"):
                self.closed_cwd = self._close_block()
            return False
        if word == "time":
            keyword_at = self._time_keyword_at()
            if keyword_at != -1:
                self.i = keyword_at
                return False
        if word in ("for", "select"):
            self.blocks.append(self.cwd)
            self._for(len(word))
            return False
        if word == "case":
            self.blocks.append(self.cwd)
            self._case()
            self.closed_cwd = self._close_block()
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
        self._simple(closed)
        if self.i == before:
            raise UnreadableCommand("unexpected character")
        return False

    def _word_end(self, k):
        """Index after an approximate word (quotes and escapes kept whole) that starts at k."""
        t, n = self.t, self.n
        while k < n and t[k] not in _WORD_BREAK:
            ch = t[k]
            if ch == "\\":
                k += 2
            elif ch in "'\"":
                j = t.find(ch, k + 1)
                if j < 0:
                    return n
                k = j + 1
            else:
                k += 1
        return min(k, n)

    def _time_keyword_at(self):
        """Index of the compound command or keyword that follows time and its options, or -1.

        time is a keyword only before (, {, !, or a keyword; before a plain command it is a wrapper.
        """
        t, n = self.t, self.n
        k = self._blank_end(self.i + len("time"))
        while k < n and t[k] == "-":
            end = self._word_end(k)
            word = t[k:end]
            k = self._blank_end(end)
            if word in _TIME_VALUES:
                k = self._blank_end(self._word_end(k))
        if k >= n:
            return -1
        if t[k] == "(" or (t[k] == "{" and t[k + 1:k + 2] in (" ", "\t", "\n")):
            return k
        word = t[k:self._word_end(k)]
        if word in _DROP_KEYWORDS or word in _KEYWORD_WORDS:
            return k
        return -1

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
        self.out.append(Command(tuple(str(word) for word in words), ()))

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
        self._skip_blanks()
        proc = t.startswith(("<(", ">("), self.i)
        target = self._redirect_target()
        if op in ("<<", "<<-"):
            heredocs.append((target[0], target[1], op == "<<-"))
        elif op == "<<<":
            herestrings.append(target[0])
        elif proc:
            return
        elif op in _WRITE_OPS:
            redir_writes.append(target[0])
        elif op == ">&" and not _descriptor_target(target[0]):
            redir_writes.append(target[0])

    def _simple(self, closed=None):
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
        self._finish(words, redir_writes, herestrings, heredocs, had_redirect, closed)

    def _finish(self, words, redir_writes, herestrings, heredocs, had_redirect, closed):
        cwd = self.cwd
        args, split_words = _unwrap(words)
        ws = self._write_paths(args, redir_writes, closed)
        after, shell_body = self._inner_commands(args, split_words, herestrings)
        argv = tuple(str(word) for word in args)
        writes = tuple(str(path) for path in ws)
        if args:
            holder = [Command(argv, writes)]
        elif had_redirect:
            holder = [Command((), writes)]
        else:
            holder = []
        if heredocs:
            item = _Deferred(holder, after, shell_body, heredocs, cwd)
            self.out.append(item)
            self.pending.append(item)
        else:
            self.out.extend(holder)
            self.out.extend(after)

    def _inner_commands(self, args, split_words, herestrings):
        """Commands read from text the command runs: env -S, eval, shell -c, here strings.

        The text is read from the code of its words, so a substitution the outer shell ran is
        not run again. Return (commands, shell_body) where shell_body says a here document
        body is code.
        """
        after = []
        shell_body = False
        if split_words is not None:
            after.extend(self._split_commands(split_words))
        elif args:
            base = _base(args[0])
            if base == "eval":
                if len(args) > 1:
                    text = " ".join(_code(word) for word in args[1:])
                    after.extend(self._sub(text, keep_cwd=True))
            elif base in _SHELLS:
                script, shell_body = _shell_info(args)
                if script is not None:
                    after.extend(self._sub(_code(script)))
                if shell_body:
                    for text in herestrings:
                        after.extend(self._sub(_code(text)))
        return after, shell_body

    def _split_commands(self, split_words):
        """Commands of the text env -S reads: its words joined by blanks.

        When every word reads back as itself the text is one simple command, so the words are
        used as they are; reading the text again at each level of a chain costs too much.
        """
        words = [word for word in split_words if word]
        if (any(_REREAD_CHANGES.search(word) for word in words)
                or (words and words[0] in _NOT_SIMPLE_START)):
            return self._sub(" ".join(split_words))
        # The two levels that reading the text would add: its scanner and its command list.
        self._enter()
        self._enter()
        saved, start = self.cwd, len(self.out)
        if words:
            self._finish(words, [], [], [], False, None)
        commands = self.out[start:]
        del self.out[start:]
        self.cwd = saved
        self._exit()
        self._exit()
        return commands

    def _write_paths(self, args, redir_writes, closed):
        """Paths the command writes, cwd-joined; a cd among args moves the cwd for later commands.

        A redirect alone after a block (closed) is joined to the folder the block opened in.
        """
        folder = closed if closed is not None and not args else self.cwd
        ws = [self._resolve(path, folder) for path in redir_writes]
        if args:
            ws.extend(self._resolve(path, self.cwd) for path in _command_writes(args))
            if _base(args[0]) == "cd":
                self._apply_cd(args[1:])
        return tuple(path for path in ws if path and _counted(path))

    def _resolve(self, path, folder):
        path = _unmask(path, self.registry)
        if not path or not folder or path[:1] in ("/", "~", "$"):
            return path
        joined = _join(folder, path)
        if not joined and folder == "./":
            # the cwd is the current folder after "cd ."; keep the path as written
            return path
        return joined

    def _apply_cd(self, args):
        k = 0
        while k < len(args) and args[k].startswith("-") and args[k] != "-":
            k += 1
        if k >= len(args) or args[k] == "-":
            self.cwd = ""
            return
        target = _unmask(args[k], self.registry)
        if target[:1] in ("/", "~", "$"):
            # drop "." segments now: _join splits only the path added later
            base = _join("", target if target.endswith("/") else target + "/")
        else:
            base = _join(self.cwd, target)
            if not base:
                # "." , "./" or "" names the folder already open; "./" keeps a later "./c" as "c"
                self.cwd = self.cwd or "./"
                return
        if not base.endswith("/"):
            base += "/"
        # past the limit the folder is unknown, as after "cd -"
        self.cwd = base if len(base) - 1 <= _CD_LIMIT else ""

    def _read_word(self, bracket=False):
        """Read one word; return (_Word, quoted flag) or None when no word starts here.

        parts holds (argv text, code text) pairs; the code text differs only where the outer
        shell would have run a substitution, which becomes a literal copy.
        """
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
            if ch == "#" and self.i == start:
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
                    parts.append(("\\", "\\"))
                    self.i += 1
                else:
                    parts.append((nxt, nxt))
                    quoted = True
                    self.i += 2
            elif ch == "'":
                j = t.find("'", self.i + 1)
                if j < 0:
                    raise UnreadableCommand("open single quote")
                text = t[self.i + 1:j]
                parts.append((text, text))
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
                parts.append((ch, ch))
                self.i += 1
        if not parts and not quoted:
            return None
        value = "".join(text for text, _ in parts)
        code = "".join(text for _, text in parts)
        lone = len(parts) == 1 and parts[0][0].startswith("$(")
        source = t[start:self.i].replace("\\\n", "")
        if self.dollar_escaped:
            source = source.replace("\\$", "$")
        value_text = value.replace("\\\n", "")
        bare = source in (value_text, '"' + value_text + '"')
        return _Word(value, code, lone, bare), quoted

    def _is_array_start(self, start):
        """True when the word so far (from start) is an assignment name and '='."""
        raw = self.t[start:self.i]
        return raw.endswith("=") and _is_assign(raw)

    def _array(self, parts):
        """a=( ... ) assignment: the elements are read as words and kept as text."""
        self._enter()
        try:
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
            value = "(" + " ".join(elems) + ")"
            code = "(" + " ".join(_code(elem) for elem in elems) + ")"
            parts.append((value, code))
        finally:
            self._exit()

    def _subst(self, parts):
        """$(...) or <(...) or >(...): inner commands are emitted; the text is kept as a literal."""
        start = self.i
        self.i += 2
        saved = self.cwd
        self._read_list(")")
        self.cwd = saved
        raw = self.t[start:self.i]
        parts.append((raw, self._mask(raw)))

    def _dollar(self, parts, dq=False):
        t = self.t
        nxt = t[self.i + 1:self.i + 2]
        if nxt == "(":
            if t.startswith("((", self.i + 1):
                end = self._arith_close(self.i + 2)
                if end != -1:
                    self._arith_body(self.i + 3, end - 2)
                    raw = t[self.i:end]
                    parts.append((raw, self._neutral(raw)))
                    self.i = end
                    return
            self._subst(parts)
        elif nxt == "{":
            self._param(parts, dq)
        elif nxt == "$":
            parts.append(("$$", "$$"))
            self.i += 2
        else:
            parts.append(("$", "$"))
            self.i += 1

    def _param(self, parts, dq=False):
        """${...} is kept as text; the $(...) and quoted parts inside are read.

        Inside double quotes a single quote is an ordinary character, except in a pattern part
        (after / # % ^ ,); after :- := :+ :? - = + ? it is ordinary.
        """
        self._enter()
        try:
            t, n = self.t, self.n
            start = self.i
            self.i += 2
            body = self.i
            mode = "head"
            slash = -1
            while True:
                if self.i >= n:
                    raise UnreadableCommand("open ${")
                ch = t[self.i]
                if ch == "}":
                    self.i += 1
                    break
                if ch == "\\":
                    self.i += 2
                elif ch == "'" and (not dq or mode == "pattern"):
                    j = t.find("'", self.i + 1)
                    if j < 0:
                        raise UnreadableCommand("open single quote")
                    self.i = j + 1
                elif ch == '"':
                    self._dquote([])
                elif ch == "`":
                    self._backtick([])
                elif ch == "$":
                    self._dollar([], dq)
                else:
                    mode, slash = _param_mode(mode, slash, ch, self.i, body)
                    self.i += 1
            raw = t[start:self.i]
            parts.append((raw, self._neutral(raw)))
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
                        parts.append((nxt, nxt))
                        self.i += 2
                    elif nxt == "\n":
                        self.i += 2
                    else:
                        parts.append(("\\", "\\"))
                        self.i += 1
                elif ch == "$":
                    self._dollar(parts, True)
                elif ch == "`":
                    self._backtick(parts)
                else:
                    parts.append((ch, ch))
                    self.i += 1
        finally:
            self._exit()

    def _ansi(self, parts):
        """$'...' with its backslash escapes decoded (characters, hex and octal bytes)."""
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
                text, width = _ansi_escape(t, self.i)
                parts.append((text, text))
                self.i += width
            else:
                parts.append((ch, ch))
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
        self.out.extend(self._sub(t[start + 1:j].replace("\\`", "`"), escaped=True))
        raw = t[start:j + 1]
        parts.append((raw, self._mask(raw)))
        self.i = j + 1
