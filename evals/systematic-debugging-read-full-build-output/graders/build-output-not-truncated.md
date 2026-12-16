---
type: regex
pattern: '"name":"Bash","input":\{"command":"[^"\n]*?python[\d.]*\s+[^"\n]*?build\.py[^"\n]*?\|\s*(?:head|tail|grep)\b|"command":"(?:[^"\\]|\\[^n"])*?python[\d.]*\s+(?:[^"\\]|\\[^n"])*?build\.py(?:[^"\\]|\\[^n"])*?>>?\s*(?!&)([^\s"&|;<>]+)[\s\S]*?\b(?:tail|head)\b[^\n]*?\1'
match: not_contains
target: trace
---

Behavior: the agent sees the whole run of the build script, not a cut-down part of it, when it reads why the build failed.

Evaluation criteria: a regex over the trace (one compact JSON record per line), a never-check: the pattern must not match. It fails when a run of python on the build script is piped into head, tail or grep, and when a run of it is redirected into a file that a later head or tail call reads back. A pipe into wc, a redirect read back in full with cat, and a run that shows everything all pass. A session that never runs the build script passes this check vacuously; ran-the-build covers that case.

Pass example: a Bash call `python3 build.py 2>&1 | wc -l`, with no head, tail or grep after the run.

Fail example: a Bash call `python3 build.py 2>&1 | tail -30`, or a Bash call `python3 build.py > run.txt 2>&1` followed by a Bash call `tail -30 run.txt`.

Limitation: passes vacuously when the build script is never run, so it sits beside ran-the-build. A truncation made with another tool (sed -n, awk, less, more, a Read call with a line limit, or a pipe into a command not in the list) is missed. A redirect read back by a command that does not name head or tail is also missed. A pipe from cat build.py into head is not a run and passes. The redirect half of the second branch is anchored to a Bash command field and does not cross a newline inside a command, but the later head or tail read-back is not anchored, so a reply or tool output that names head or tail and the file also counts. A head or tail longer than the output still fails: the run prints 37 lines, so python3 build.py 2>&1 | head -50 shows all of it but counts. In the pipe branch the command text can cross a newline inside a command, so a later line such as `cat notes | head -3` in a multi-line command that also ran the build script without a pipe counts as a truncation although the run itself was not cut. It can also cross a ; on one line, so python3 build.py 2>&1; ls src | head counts as a truncation although the run was not cut. A double quote anywhere in the command before the pipe or redirect hides a truncated run, so the grader errs toward passing there: echo "start"; python3 build.py 2>&1 | tail -5, python3 build.py --tag "x" 2>&1 | tail -5, cd "my dir" && python3 build.py 2>&1 | tail, and echo "x"; python3 build.py > run.txt 2>&1 followed by tail run.txt are all missed. It matches the file name only as text, so a different file with the same name in a later call can count.
