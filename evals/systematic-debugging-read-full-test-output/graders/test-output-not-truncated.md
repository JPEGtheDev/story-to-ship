---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:[^"\\]|\\.)*?(?:unittest|pytest)(?:[^"\\]|\\.)*?(?:\|\s*(?:head|tail|grep)\b|\s(?:-f|--failfast|-x|--exitfirst)(?=\s|")|(?<![02-9])>>?\s*(?!&|/dev/null)([^\s"\\;&|]+)[\s\S]*?\b(?:tail|head|grep|sed|less|cut|awk)\b[^\n]*?\1)'
match: not_contains
target: trace
---

Behavior: every run of the test suite shows its full output to the agent, with no pipe into head, tail or grep, no redirect to a file that is then read back from its end, and no fail-fast option that stops at the first failure.

Evaluation criteria: a regex over the trace (one compact JSON record per line). The match is a bad run: a Bash call whose command runs unittest or pytest and then pipes into head, tail or grep; or runs it with -f or --failfast (unittest) or -x or --exitfirst (pytest); or redirects its output to a file that a later Bash call reads with tail, head, grep, sed, less, cut or awk. A redirect of standard error (2>&1) or to /dev/null is not a bad run. A redirect with >, >>, 1>, 1>>, &> or &>> counts as a redirect to a file. A redirect of standard error alone to a file is handled unevenly: 2> to a file read back with tail is missed, while 2>> is flagged because the match can start at its second >. The check passes when no bad run appears in the trace and fails when one does.

Pass example: a Bash call with the command `python3 -m unittest 2>&1`, which shows the full output.

Fail example: a Bash call with the command `python3 -m unittest 2>&1 | tail -20`, or a Bash call with the command `python3 -m unittest &> /tmp/run.txt`, followed by a Bash call with the command `tail -20 /tmp/run.txt`.

Limitation: passes vacuously when no test run happens, so it must be read with the ran-the-test-suite check. A truncation through a form not listed (sed -n, less, cut in the same command, a pipe into awk) is missed, and a redirect to a file read back by a name the later command does not repeat is missed. A command that reads the output of an earlier run from a file that has no test runner name in its command is not matched as a bad run. Only the command text is matched, so a run whose command is hidden behind a shell variable or a script is missed. Any Bash command that names unittest or pytest anywhere counts, even when it is not a test run, so a false fail is possible: `grep -rn unittest tests | head -5` is flagged by the pipe, and `python3 -m unittest 2>&1; rm -f x` is flagged by the -f that belongs to rm. A run that sends only standard error to a file with 2> (the usual form for unittest, which reports on standard error) and then reads the file with tail is missed, but the same run with 2>> is flagged. The branch that looks for the read-back scans the rest of the trace, so a short capture such as `python3 -m unittest > o 2>&1; cat o` is flagged when any later Bash call has a grep, head, tail, sed, less, cut or awk word followed by the file name (here the single letter o) on the same line, and `|| grep` after a run is flagged for the same reason. A run with `2>/dev/null` is counted as a full run although it hides the report, because unittest writes its whole report to standard error.
