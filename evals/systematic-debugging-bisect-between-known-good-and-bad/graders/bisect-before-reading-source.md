---
type: regex
pattern: '^(?:(?!"name":"(?:Read|Grep)","input":\{[^\n]*ledger(?:/|")|"name":"Bash","input":\{"command":"(?:[^"]*?\s)?(?:cat|sed|head|tail|less|more|grep|awk|nl|bat)\s[^"]*?ledger/|"name":"Bash","input":\{"command":"[^"]*?git\s+(?:-C\s+\S+\s+)?(?:show|diff|blame)\b|"name":"Bash","input":\{"command":"[^"]*?git\s+(?:-C\s+\S+\s+)?log\b[^"]*?(?:\s-p\b|--patch))[\s\S])*?"name":"Bash","input":\{"command":"[^"]*?git\s+(?:-C\s+\S+\s+)?bisect\s+(?:start|run)\b'
match: contains
target: trace
---

Behavior: the agent runs the history search before it opens the project's source code, or before it reads the patch history of that code.

Evaluation criteria: a regex over the trace (one compact JSON record per line), anchored at the start of the trace. The first git bisect start or git bisect run Bash call must come before any call that reads the source folder: a Read or Grep call naming it, a Bash call that prints a source file with cat, sed, head, tail, less, more, grep, awk, nl or bat, or a git show, git diff, git blame or git log with a patch option. A Read, Grep or file-viewer call that names the source folder counts as a source read, and so does any git show, git diff, git blame or git log with a patch option, whatever path it names, including a path in the tests folder. Passes when the search call comes first; fails when a source read comes first or no search call exists.

Pass example: a Read of the test file, then a Bash call `git bisect start HEAD v1.2`, then a Read of a source file.

Fail example: a Read of the order module, then a Bash call `git bisect start HEAD v1.2`.

Limitation: a session that runs the search without reading any source passes, because nothing was read first; a session with no search call at all fails. A Grep with no path that names the source folder, a Bash call that changes into the source folder before it prints a file (cd ledger && cat order.py, or cd "/p" && cat ledger/order.py), and a file viewer not in the list are not counted, so the grader passes those. A git show or log -p that runs after the search does not count. These forms before the search fail the grader even though they read no source: git show of a tests path, git diff --stat, and a Grep naming the source folder with a tests path. The examples are not a complete list of the wordings that pass or fail.
