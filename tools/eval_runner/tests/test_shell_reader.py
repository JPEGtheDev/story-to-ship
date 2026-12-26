"""Unit test pinning what the shell reader reads, against the case table."""

from __future__ import annotations

import unittest

from tools.eval_runner.shell_reader import UnreadableCommand, read_commands

# Cases for read_commands. Each entry: (name, shell text, expected list of (argv, writes)).
# A command with no writes has writes (). UNREADABLE means read_commands raises UnreadableCommand.
# These are the wanted behavior. Copy them into the test as they are.
UNREADABLE = None
NL = "\n"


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
]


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
