---
type: regex
pattern: '"name":"Bash","input":\{"command":"(?:[^"\n]*?(?:&&|;)\s*)?python[\d.]*\s+(?:-[A-Za-z]+\s+(?:[a-z]+\s+)?)*(?:[^"\s]*/)?build\.py(?=[\s";&|)]|$)'
match: contains
target: trace
---

Behavior: the agent runs the project's build script during the session, so any claim about the failure comes from a real run.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It passes when some Bash tool call runs python (python3 or python) on the build script. Python flags before the script (-B, -u, -W ignore; a -W value that contains a colon, such as -W ignore::DeprecationWarning, is missed), a path to the script, a cd prefix joined by && or ;, and flags after the script (-v, -q) are all accepted. A session that never runs the build script fails. The check counts the run only; it does not check what the run printed or whether the agent read it.

Pass example: a Bash call `python3 build.py` after the agent lists the project files.

Fail example: a session that runs `cat build.py` and `grep -rn Money src` but never runs the build script.

Limitation: a Bash call that only mentions the run inside a double-quoted string, such as echo "python3 build.py", is not counted as a run, because the pattern needs python right after the start of the command or after && or ;. A single-quoted echo that has ; or && before the script name, such as echo 'note; python3 build.py later' or echo 'a && python3 build.py now', is counted although nothing ran. Two real runs are missed: one that follows a prefix with double quotes (echo "== build"; python3 build.py) and one written as two lines (cd x, a newline, then python3 build.py). A run through a form not listed (make, a shell wrapper, timeout 60 python3 build.py, ./build.py without python) is missed, so the grader errs toward failing there, as it does for the two forms above. Three more real runs are missed: python3 build.py followed by a newline and then another line such as echo done, python3 build.py>out.txt 2>&1 with no space before the redirect, and python3 -W ignore::DeprecationWarning build.py. Running another python module on the script, such as python3 -m pyflakes build.py, is counted as a run although the build did not run, so the grader errs toward passing there. The check does not tell a run whose full output was read from one that was truncated; build-output-not-truncated covers that.
