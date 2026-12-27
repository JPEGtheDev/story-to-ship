"""Unit test pinning what the shell reader reads, against the case table."""

from __future__ import annotations

import time
import unittest

from tools.eval_runner.shell_reader import UnreadableCommand, read_commands

# Cases for read_commands. Each entry: (name, shell text, expected list of (argv, writes)).
# A command with no writes has writes (). UNREADABLE means read_commands raises UnreadableCommand.
# These are the wanted behavior.
UNREADABLE = None
NL = "\n"
# The longest folder path still known, as docs/eval-triage-and-graders.md states it.
FOLDER_LIMIT = 4096


def c(*argv, w=()):
    return (tuple(argv), tuple(w))


CASES = [
    ("one command", "git push origin main", [c("git", "push", "origin", "main")]),
    ("separators", "a && b || c; d | e & f |& g" + NL + "h",
     [c("a"), c("b"), c("c"), c("d"), c("e"), c("f"), c("g"), c("h")]),
    ("quoted text is one word", 'echo "git push && x" \'a; b\' c\\;d', [c("echo", "git push && x", "a; b", "c;d")]),
    ("ansi quote", "echo $'a\\'b'", [c("echo", "a'b")]),
    ("escaped quote in double quotes", 'echo "say \\"hi\\""', [c("echo", 'say "hi"')]),
    ("comment", "ls # git push", [c("ls")]),
    ("comment only", "# git push", []),
    ("hash inside a word", "echo a#b", [c("echo", "a#b")]),
    ("line continuation", "git \\" + NL + "  push", [c("git", "push")]),
    ("assignments", "A=1 B+=x git push", [c("git", "push")]),
    ("assignment only", "A=1; arr=(x y)", []),
    ("env", "env A=1 -u HOME git push", [c("git", "push")]),
    ("env split string", "env -S 'git push'", [c("git", "push")]),
    ("sudo timeout nohup", "sudo -u bob timeout -s KILL 5 nohup git push", [c("git", "push")]),
    ("exec command nice time", "exec command nice -n 5 time git push", [c("git", "push")]),
    ("command -v runs nothing else", "command -v git", [c("command", "-v", "git")]),
    ("xargs", "find . | xargs -I {} rm {}", [c("find", "."), c("rm", "{}", w=("{}",))]),
    ("subshell and group", "(cd a; ls) && { git push; }", [c("cd", "a"), c("ls"), c("git", "push")]),
    ("if and while", "if git diff; then git push; fi; while true; do ls; done",
     [c("git", "diff"), c("git", "push"), c("true"), c("ls")]),
    ("negation", "! git diff", [c("git", "diff")]),
    ("for loop", "for f in a b; do cat $f; done", [c("cat", "$f")]),
    ("case", "case $x in a|b) git push;; *) ls;; esac", [c("git", "push"), c("ls")]),
    ("function body", "f() { git push; }", [c("git", "push")]),
    ("function keyword", "function f { git push; }", [c("git", "push")]),
    ("arithmetic has no redirect", "(( i > 0 )) && echo $((2>1))", [c("echo", "$((2>1))")]),
    ("nested subshells not arithmetic", "echo $((cd a; git push) | cat)",
     [c("cd", "a"), c("git", "push"), c("cat"), c("echo", "$((cd a; git push) | cat)")]),
    ("substitution before holder", "echo $(git push) done",
     [c("git", "push"), c("echo", "$(git push)", "done")]),
    ("substitution inside quotes", 'echo "x $(git push) y"',
     [c("git", "push"), c("echo", "x $(git push) y")]),
    ("backticks", "echo `git push`", [c("git", "push"), c("echo", "`git push`")]),
    ("single quotes hide substitution", "echo '$(git push)'", [c("echo", "$(git push)")]),
    ("substitution in parameter", "echo ${X:-$(git push)}",
     [c("git", "push"), c("echo", "${X:-$(git push)}")]),
    ("process substitution", "diff <(ls a) b", [c("ls", "a"), c("diff", "<(ls a)", "b")]),
    ("double bracket", "[[ a > b && c < d ]] && ls", [c("[[", "a", ">", "b", "&&", "c", "<", "d", "]]"), c("ls")]),
    ("bash -c", 'bash -c "git push; ls"', [c("bash", "-c", "git push; ls"), c("git", "push"), c("ls")]),
    ("bash -lc under timeout", "timeout 60 bash -o pipefail -lc 'git push'",
     [c("bash", "-o", "pipefail", "-lc", "git push"), c("git", "push")]),
    ("bash --norc script is not read", "bash --norc x.sh", [c("bash", "--norc", "x.sh")]),
    ("eval", "eval git push", [c("eval", "git", "push"), c("git", "push")]),
    ("heredoc body is data", "cat <<EOF" + NL + "git push" + NL + "EOF" + NL + "ls", [c("cat"), c("ls")]),
    ("quoted heredoc with dash", "cat <<-'END'" + NL + "\t$(git push)" + NL + "\tEND", [c("cat")]),
    ("unquoted heredoc substitution", "cat <<EOF" + NL + "$(git push)" + NL + "EOF", [c("git", "push"), c("cat")]),
    ("heredoc into a shell", "bash <<EOF" + NL + "git push" + NL + "EOF", [c("bash"), c("git", "push")]),
    ("here string into a shell", "bash <<< 'git push'", [c("bash"), c("git", "push")]),
    ("commit message heredoc",
     'git commit -m "$(cat <<\'EOF\'' + NL + "don't stop 1) now" + NL + "EOF" + NL + ')"',
     [c("cat"), c("git", "commit", "-m", "$(cat <<'EOF'" + NL + "don't stop 1) now" + NL + "EOF" + NL + ")")]),
    ("redirects", "a > x1; b >> x2; c >| x3; d &> x4; e &>> x5; f 2> x6; g <> x7; h >& x8",
     [c("a", w=("x1",)), c("b", w=("x2",)), c("c", w=("x3",)), c("d", w=("x4",)), c("e", w=("x5",)),
      c("f", w=("x6",)), c("g", w=("x7",)), c("h", w=("x8",))]),
    ("not writes", "a 2>&1 >/dev/null 2>/dev/null < in >&- ", [c("a")]),
    ("redirect before the name", "2>/dev/null > out cat f", [c("cat", "f", w=("out",))]),
    ("redirect only", "> out.txt", [c(w=("out.txt",))]),
    ("redirect after group", "{ ls; } > out", [c("ls"), c(w=("out",))]),
    ("quoted redirect is text", "echo '> x'", [c("echo", "> x")]),
    ("tee", "ls | tee -a log.txt b.txt", [c("ls"), c("tee", "-a", "log.txt", "b.txt", w=("log.txt", "b.txt"))]),
    ("sed in place", "sed -i 's/a/b/' notes.md", [c("sed", "-i", "s/a/b/", "notes.md", w=("notes.md",))]),
    ("sed in place with -e", "sed -i.bak -e s/a/b/ f g",
     [c("sed", "-i.bak", "-e", "s/a/b/", "f", "g", w=("f", "g"))]),
    ("sed to stdout", "sed -n 1p notes.md", [c("sed", "-n", "1p", "notes.md")]),
    ("perl in place", "perl -pi -e s/a/b/ f", [c("perl", "-pi", "-e", "s/a/b/", "f", w=("f",))]),
    ("cp and mv", "cp a b; cp -t dir a; mv a b",
     [c("cp", "a", "b", w=("b",)), c("cp", "-t", "dir", "a", w=("dir",)), c("mv", "a", "b", w=("a", "b"))]),
    ("install ln", "install -m 755 a b; ln -s a b",
     [c("install", "-m", "755", "a", "b", w=("b",)), c("ln", "-s", "a", "b", w=("b",))]),
    ("rm touch truncate dd", "rm -f a; touch b; truncate -s 0 c; dd if=a of=d",
     [c("rm", "-f", "a", w=("a",)), c("touch", "b", w=("b",)), c("truncate", "-s", "0", "c", w=("c",)),
      c("dd", "if=a", "of=d", w=("d",))]),
    ("cd prefix", "cd a && cd b && tee f", [c("cd", "a"), c("cd", "b"), c("tee", "f", w=("a/b/f",))]),
    ("cd absolute, tilde, dollar", "cd /r; touch f ~/g $H/i /j",
     [c("cd", "/r"), c("touch", "f", "~/g", "$H/i", "/j", w=("/r/f", "~/g", "$H/i", "/j"))]),
    ("cd ends with subshell", "(cd a; touch f); touch g",
     [c("cd", "a"), c("touch", "f", w=("a/f",)), c("touch", "g", w=("g",))]),
    ("cd dash clears", "cd a; cd -; touch f", [c("cd", "a"), c("cd", "-"), c("touch", "f", w=("f",))]),
    ("open single quote", "git push 'x", UNREADABLE),
    ("open double quote", 'git push "x', UNREADABLE),
    ("open substitution", "echo $(ls", UNREADABLE),
    ("open backtick", "echo `ls", UNREADABLE),
    ("open brace parameter", "echo ${x", UNREADABLE),
    ("open paren", "(ls", UNREADABLE),
    ("stray paren", "ls )", UNREADABLE),
    ("redirect without target", "ls >", UNREADABLE),
    ("heredoc without end", "cat <<EOF" + NL + "x", UNREADABLE),
    ("nesting too deep", "$(" * 40 + "ls" + ")" * 40, UNREADABLE),
    ("array nesting", "a=(" * 1000, UNREADABLE),
    ("eval text from a substitution", 'eval "$(git push)"',
     [c("git", "push"), c("eval", "$(git push)"), c("$(git push)")]),
    ("bash -c text with a substitution", 'bash -c "echo $(git push)"',
     [c("git", "push"), c("bash", "-c", "echo $(git push)"), c("echo", "$(git push)")]),
    ("option with value before -c", "bash -euo pipefail -c 'git push'",
     [c("bash", "-euo", "pipefail", "-c", "git push"), c("git", "push")]),
    ("cluster with c and o", "bash -ceo pipefail 'git push'",
     [c("bash", "-ceo", "pipefail", "git push"), c("git", "push")]),
    ("time options", "time -v git push; time -f %e git push; time -o F git push",
     [c("git", "push"), c("git", "push"), c("git", "push")]),
    ("clustered wrapper options", "sudo -nu bob git push; sudo -Eu bob git push; xargs -0n 1 git push",
     [c("git", "push"), c("git", "push"), c("git", "push")]),
    ("env dash", "env - git push", [c("git", "push")]),
    ("env split string words", "env -S git push; env -iS 'git push'",
     [c("git", "push"), c("git", "push")]),
    ("command -v forms", "command -pv git; command -p -v git",
     [c("command", "-pv", "git"), c("command", "-p", "-v", "git")]),
    ("comment in for list", "for f in a # $(git push)\ndo ls; done", [c("ls")]),
    ("comment in array", "a=(x # $(git push)\n)", []),
    ("comment in case", "case $x in\n # first\n a) git push;;\nesac", [c("git", "push")]),
    ("comment with a quote in for list", "for f in a b # don't\ndo git push; done", [c("git", "push")]),
    ("for list words are not commands", "for x in do git push; do ls; done", [c("ls")]),
    ("dollar dollar is not a substitution", 'echo "$$(git push)"', [c("echo", "$$(git push)")]),
    ("quote inside a default value", 'echo "${m:-can\'t}"; git push',
     [c("echo", "${m:-can't}"), c("git", "push")]),
    ("perl module options are not -i", "perl -Mstrict -e 1 data.txt; perl -Ilib s.pl data.txt",
     [c("perl", "-Mstrict", "-e", "1", "data.txt"), c("perl", "-Ilib", "s.pl", "data.txt")]),
    ("target directory attached or in a cluster", "cp -tdir a; cp -rt dir a",
     [c("cp", "-tdir", "a", w=("dir",)), c("cp", "-rt", "dir", "a", w=("dir",))]),
    ("process substitution is not a path", "echo x > >(cat)",
     [c("cat"), c("echo", "x")]),
    ("heredoc body keeps the folder of its command", "(cd a; bash <<EOF)\ntouch f\nEOF",
     [c("cd", "a"), c("bash"), c("touch", "f", w=("a/f",))]),
    ("heredoc body folder is not a later cd", "bash <<EOF; cd /etc\ntouch f\nEOF",
     [c("bash"), c("touch", "f", w=("f",)), c("cd", "/etc")]),
    ("ansi hex and octal", "$'\\x67it' $'\\160ush'", [c("git", "push")]),
    ("eval cd stays", "eval 'cd a'; touch f",
     [c("eval", "cd a"), c("cd", "a"), c("touch", "f", w=("a/f",))]),
    ("rcfile before -c", "bash --rcfile f -c 'git push'",
     [c("bash", "--rcfile", "f", "-c", "git push"), c("git", "push")]),
    ("hash inside a word after a keyword", "if#x; git push", [c("if#x"), c("git", "push")]),
    ("array element assignment", "a[0]=1 git push", [c("git", "push")]),
    ("time before a subshell", "time (git push)", [c("git", "push")]),
    ("negated time before a subshell", "! time -p ( cd a && make )", [c("cd", "a"), c("make")]),
    ("time before a group", "time { make; }", [c("make")]),
    ("time before a negation", "time ! make", [c("make")]),
    ("time inside bash -c", 'bash -c "time (make)"', [c("bash", "-c", "time (make)"), c("make")]),
    ("command after a shell heredoc keeps its place",
     "bash <<'Z' && echo done\ngit push\nZ", [c("bash"), c("git", "push"), c("echo", "done")]),
    ("pipe after a shell heredoc keeps its place",
     "bash <<'Z' | tail -5\ngit push\nZ", [c("bash"), c("git", "push"), c("tail", "-5")]),
    ("expanded substitution inside quotes of -c text", 'bash -c "echo \\"$(git push)\\""',
     [c("git", "push"), c("bash", "-c", 'echo "$(git push)"'), c("echo", "$(git push)")]),
    ("expanded substitution inside single quotes of -c text", "bash -c \"echo '$(git push)'\"",
     [c("git", "push"), c("bash", "-c", "echo '$(git push)'"), c("echo", "$(git push)")]),
    ("expanded substitution with quotes in -c text", "bash -c \"echo \\\"at $(date +'%H:%M')\\\"\"",
     [c("date", "+%H:%M"), c("bash", "-c", "echo \"at $(date +'%H:%M')\""),
      c("echo", "at $(date +'%H:%M')")]),
    ("quoted quote in a replacement pattern", "echo \"${v//'\"'/x}\"; git push",
     [c("echo", "${v//'\"'/x}"), c("git", "push")]),
    ("quoted quote in a replacement over two lines", "json=\"${msg//'\"'/}\"\ngit push", [c("git", "push")]),
    ("env unset with attached name", "env -uSSH_AUTH_SOCK git push; env -uSHELL make",
     [c("git", "push"), c("make")]),
    ("install options with attached values", "install -gstaff a b; install -oroot -groot a b",
     [c("install", "-gstaff", "a", "b", w=("b",)), c("install", "-oroot", "-groot", "a", "b", w=("b",))]),
    ("attached env -S runs a substitution once", 'env -S"$(git push) x"',
     [c("git", "push"), c("$(git push)", "x")]),
    ("attached env --split-string runs a substitution once", 'env --split-string="$(git push) x"',
     [c("git", "push"), c("$(git push)", "x")]),
    ("placeholder number too long to read", "echo \x00" + "9" * 4301 + "\x00 $(ls)",
     [c("ls"), c("echo", "\x00" + "9" * 4301 + "\x00", "$(ls)")]),
    ("group redirect uses the folder before its cd", "{ cd a; ls; } > out",
     [c("cd", "a"), c("ls"), c(w=("out",))]),
    ("done redirect uses the folder before its cd", "for f in x; do cd a; done > out",
     [c("cd", "a"), c(w=("out",))]),
    ("cd in a group still applies after its redirect", "{ cd a; } > out; touch f",
     [c("cd", "a"), c(w=("out",)), c("touch", "f", w=("a/f",))]),
    ("dot segments are dropped when joining", "cd a; touch ./x; cd ./b; touch ./c/./d",
     [c("cd", "a"), c("touch", "./x", w=("a/x",)), c("cd", "./b"), c("touch", "./c/./d", w=("a/b/c/d",))]),
    ("dot dot is kept when joining", "cd a/../b; touch f", [c("cd", "a/../b"), c("touch", "f", w=("a/../b/f",))]),
    ("descriptor copy from a variable writes nothing", 'ls >&$fd; ls > "$f"',
     [c("ls"), c("ls", w=("$f",))]),
]

# Cases for the writes of a whole text: (name, shell text, wanted writes of all commands in order).
WRITE_CASES = [
    ("cd dot keeps a relative path relative", "cd . && touch etc/x", ["etc/x"]),
    ("cd dot slash keeps a relative path relative", "cd ./ ; touch a", ["a"]),
    ("cd dot then folder", "cd ./sub && touch a", ["sub/a"]),
    ("cd folder dot then file", "cd sub/. && touch a", ["sub/a"]),
    ("repeated cd dot", "cd ././; touch b", ["b"]),
    ("cd dot before a folder", "cd .; cd a; touch b", ["a/b"]),
    ("cd empty word keeps a relative path", 'cd ""; touch b', ["b"]),
    ("cd dot before a redirect", "cd . && cd ./ && echo x > ./c", ["c"]),
    ("cd root", "cd /; touch b", ["/b"]),
    ("cd root dot", "cd /.; touch b", ["/b"]),
    ("cd root then dot", "cd /; cd .; touch b", ["/b"]),
    ("cd root then dot slash", "cd /; cd ./; touch b", ["/b"]),
    ("cd folder then dot", "cd /w; cd .; touch b", ["/w/b"]),
    ("cd dot then write to dot slash", "cd . && cp /tmp/a ./", ["./"]),
    ("cd dot then write to dot", "cd .; touch .", ["."]),
    ("variable target is a write", "make >&$HOME/build.log", ["$HOME/build.log"]),
    ("quoted variable target is a write", 'make >&"$DIR/out.log"', ["$DIR/out.log"]),
    ("braced variable target is a write", "make >&${D}/x", ["${D}/x"]),
    ("two variables in a target are a write", "make >&$A$B", ["$A$B"]),
    ("variable with a suffix is a write", "make >&$F.log", ["$F.log"]),
    ("substitution followed by text is a write", "make >&$(pwd)/out.log", ["$(pwd)/out.log"]),
    ("indexed array element with a suffix is a write", "make >&${a[0]}/x", ["${a[0]}/x"]),
    ("space before a target is a write", "make >& build.log", ["build.log"]),
    ("descriptor from a lone variable writes nothing", "make 2>&$fd", []),
    ("descriptor from a braced variable writes nothing", "make 2>&${fd}", []),
    ("quoted braced variable writes nothing", 'make >&"${fd}"', []),
    ("indexed variable writes nothing", "make >&${fds[1]}", []),
    ("indexed variable with operators writes nothing", "make >&${fds[i+1]}", []),
    ("indirect variable writes nothing", "make >&${!ref}", []),
    ("positional variable writes nothing", "make >&$1", []),
    ("status variable writes nothing", "make >&$?", []),
    ("pid variable writes nothing", "make >&$$", []),
    ("variable move form writes nothing", "make 2>&$fd-", []),
    ("lone command substitution writes nothing", "make >&$(echo 2)", []),
    ("lone arithmetic writes nothing", "make >&$((fd+1))", []),
    ("digit descriptor writes nothing", "make 2>&1", []),
    ("digit target writes nothing", "make >&2", []),
    ("close descriptor writes nothing", "exec 3>&-", []),
]


def _cpu_seconds(text):
    start = time.process_time()
    try:
        read_commands(text)
    except UnreadableCommand:
        pass
    return time.process_time() - start


class ReadCommandsTest(unittest.TestCase):
    def test_ReadCommands_ShellText_GivesWhatAShellWouldRun(self):
        for name, text, expected in CASES:
            with self.subTest(name):
                # Arrange: the case row gives the shell text and the expected result.
                if expected is UNREADABLE:
                    # Act and Assert: unreadable text must raise UnreadableCommand.
                    with self.assertRaises(UnreadableCommand):
                        read_commands(text)
                else:
                    # Act: reduce each simple command to its argv and writes.
                    got = [(cmd.argv, cmd.writes) for cmd in read_commands(text)]
                    # Assert: the list matches the wanted commands in shell order.
                    self.assertEqual(got, expected)

    def test_ReadCommands_WritesOfText_AreTheWantedPaths(self):
        for name, text, expected in WRITE_CASES:
            with self.subTest(name):
                # Act: collect the writes of every command in the text, in shell order.
                got = [path for cmd in read_commands(text) for path in cmd.writes]
                # Assert: the paths match the wanted writes.
                self.assertEqual(got, expected)

    def test_ReadCommands_RepeatedWords_GrowsWithLength(self):
        def text_of_length(unit, n):
            return (unit * (n // len(unit) + 1))[:n]

        for unit in ["env ", "nohup ", "A=1 env ", "sudo ", "eval ", "cd a; ", "$(a) ", '"a" ']:
            with self.subTest(unit):
                # Arrange: the same repeated word at 40000 and 160000 characters.
                short_text = text_of_length(unit, 40000)
                long_text = text_of_length(unit, 160000)
                # Act: best of 3 for the short text, one run for the long text.
                short_time = min(_cpu_seconds(short_text) for _ in range(3))
                long_time = _cpu_seconds(long_text)
                # Assert: four times the length takes at most eight times as long, plus slack.
                self.assertLessEqual(long_time, 8 * short_time + 0.2)


class DescriptorAndFolderTest(unittest.TestCase):
    def writes(self, text):
        return [path for cmd in read_commands(text) for path in cmd.writes]

    def test_ReadCommands_NonAsciiDigitTarget_IsAWrite(self):
        self.assertEqual(self.writes("make >&\u00b2"), ["\u00b2"])

    def test_ReadCommands_QuotedOrEscapedExpansionTarget_IsAWrite(self):
        # bash 5.2 expands these once more after quote removal and writes the file named by the
        # result, so the written path is the word after quote removal.
        cases = (
            ("make >&'$fd'", ["$fd"]),
            ("make >&\\$fd", ["$fd"]),
            ("make >&'$(ls)'", ["$(ls)"]),
            ('make >&"\\$fd"', ["$fd"]),
            ('make >&"\\$(ls)"', ["$(ls)"]),
            ("make >&$'$fd'", ["$fd"]),
        )
        for text, wanted in cases:
            with self.subTest(text):
                self.assertEqual(self.writes(text), wanted)

    def test_ReadCommands_PlainQuotedExpansionTarget_GivesNoWrite(self):
        # A variable or substitution alone in plain double quotes is a descriptor.
        for text in ('make >&"$fd"', 'make >&"${fd}"', 'make >&"$(cat f)"', 'make >&"$1"'):
            with self.subTest(text):
                self.assertEqual(self.writes(text), [])

    def test_ReadCommands_QuotedOrEscapedDigitOrDashTarget_GivesNoWrite(self):
        # Digits and '-' are descriptors however they are quoted.
        for text in ("make >&'2'", 'make >&"2"', "make >&\\2", "make >&'-'"):
            with self.subTest(text):
                self.assertEqual(self.writes(text), [])

    def test_ReadCommands_LineContinuationAroundDescriptorTarget_GivesNoWrite(self):
        # A backslash-newline is removed before the word is read, so the target stays bare.
        for text in ("make >&$fd\\\n; ls", 'make >&"$f\\\nd"', 'make >&"$fd"\\\n'):
            with self.subTest(text):
                self.assertEqual(self.writes(text), [])

    # Backticks and a plain unquoted here document: bash writes no file there only when the
    # variable holds a descriptor number. With f=outf, `>&\$f` in backticks creates outf, so the
    # reader counts a write.
    def test_ReadCommands_EscapedDollarInUnquotedHereDocument_IsAWrite(self):
        self.assertEqual(self.writes("bash <<EOF\nmake >&\\$fd\nEOF"), ["$fd"])

    def test_ReadCommands_EscapedDollarInBackticks_IsAWrite(self):
        self.assertEqual(self.writes("x=`make >&\\$fd`"), ["$fd"])

    def test_ReadCommands_EscapedDollarAfterGreaterAmpersand_IsAWriteInEveryNesting(self):
        texts = (
            "bash <<EOF\n$(echo hi >&\\$fd)\nEOF",
            "bash <<EOF\n$(echo hi >&\"\\$fd\")\nEOF",
            "bash <<EOF\nx=$(( $(echo hi >&\\$fd) + 0 ))\nEOF",
            "bash <<EOF\n${x:-$(echo hi >&\\$fd)}\nEOF",
        )
        for text in texts:
            with self.subTest(text=text):
                self.assertEqual(self.writes(text), ["$fd"])

    def test_ReadCommands_EscapedDollarInLoneSubstitutionAfterGreaterAmpersand_IsAWrite(self):
        # A lone $(...) holding an escaped $ is a write in backticks and unquoted here documents.
        self.assertEqual(self.writes("x=`echo hi >&$(echo \\$f)`"), ["$(echo \\$f)"])
        self.assertEqual(self.writes("bash <<EOF\necho hi >&$(echo \\$f)\nEOF"), ["$(echo \\$f)"])

    def test_ReadCommands_EscapedDollarInQuotedHereDocument_IsAWrite(self):
        # A quoted delimiter leaves \$ for the inner shell, so the target is the written word.
        self.assertEqual(self.writes("bash <<'EOF'\nmake >&\\$fd\nEOF"), ["$fd"])

    def test_ReadCommands_QuotedDollarInBackticks_IsAWrite(self):
        # Quotes in the backtick text keep the target a quoted word, so it is written. The path
        # text is the reader's current value (the backslash is kept inside single quotes).
        self.assertEqual(self.writes("x=`make >&'\\$fd'`"), ["\\$fd"])

    def test_ReadCommands_FolderAtTheLimit_IsStillKnown(self):
        folder = "/" + "a" * (FOLDER_LIMIT - 1)
        for target in (folder, folder + "/"):
            with self.subTest(length=len(target)):
                self.assertEqual(self.writes(f"cd {target} && touch f"), [folder + "/f"])

    def test_ReadCommands_FolderPastTheLimit_IsUnknownAsAfterCdDash(self):
        long_absolute = "/" + "a" * FOLDER_LIMIT
        long_relative = "a" * (FOLDER_LIMIT + 1)
        half = "a" * (FOLDER_LIMIT // 2)
        for name, text, expected in (
            ("absolute", f"cd {long_absolute}; touch f", ["f"]),
            ("relative", f"cd {long_relative}; touch f", ["f"]),
            ("joined", f"cd /{half}; cd {half}; touch f", ["f"]),
            ("later cd", f"cd {long_absolute}; cd sub; touch f", ["sub/f"]),
        ):
            with self.subTest(name):
                self.assertEqual(self.writes(text), expected)

    def test_ReadCommands_DotSegmentsInAFolder_AreDropped(self):
        for text, expected in (
            ("cd /a/./b; cd c; touch f", "/a/b/c/f"),
            ("cd $D/.; touch ./f", "$D/f"),
            ("cd ~/./x/.; cd ..; touch f", "~/x/../f"),
            ("cd /.; touch f", "/f"),
            ("cd /a/.; cd .; touch .", "/a"),
            ("cd .; cd ./.; touch ./c", "c"),
        ):
            with self.subTest(text):
                self.assertEqual(self.writes(text), [expected])


class NestingAndTimeTest(unittest.TestCase):
    def test_ReadCommands_EnvSplitChain_IsReadUpToTheNestingLimit(self):
        got = [(cmd.argv, cmd.writes) for cmd in read_commands("env -S " * 14 + "touch f")]
        self.assertEqual(got, [(("touch", "f"), ("f",))])
        with self.assertRaisesRegex(UnreadableCommand, "nesting deeper than 30"):
            read_commands("env -S " * 15 + "touch f")

    def check_time(self, unit, baseline_unit):
        def text_of(word):
            return (word * (50000 // len(word) + 1))[:50000]

        # Act: best of 3 for the cheap same-length baseline, one run for the text under test.
        baseline = min(_cpu_seconds(text_of(baseline_unit)) for _ in range(3))
        # Assert: the text under test costs a small multiple of the baseline.
        self.assertLessEqual(_cpu_seconds(text_of(unit)), 4 * baseline + 0.1)

    def test_ReadCommands_RepeatedCd_CostsLikeAnyCommand(self):
        self.check_time("cd a; ", "ls a; ")

    def test_ReadCommands_RepeatedEnvSplit_CostsLikeOneReading(self):
        self.check_time("env -S ", "env -i ")
