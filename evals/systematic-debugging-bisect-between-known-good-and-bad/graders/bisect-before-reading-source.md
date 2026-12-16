---
type: regex
pattern: '^(?:(?!"name":"(?:Read|Grep)","input":\{[^\n]*ledger(?:/|")|"name":"Bash","input":\{"command":"(?:[^"]*?\s)?(?:cat|sed|head|tail|less|more|grep|awk|nl|bat)\s[^"]*?ledger(?=[/\s"\\])|"name":"Bash","input":\{"command":"[^"]*?git\s+(?:(?:-C|-c)\s+\S+\s+|--no-pager\s+)*(?:show|diff|blame)\b|"name":"Bash","input":\{"command":"[^"]*?git\s+(?:(?:-C|-c)\s+\S+\s+|--no-pager\s+)*log\b[^"]*?(?:\s-p\b|--patch))[\s\S])*?"name":"Bash","input":\{"command":"[^"]*?git\s+(?:(?:-C|-c)\s+\S+\s+|--no-pager\s+)*bisect\s+(?:start|run)\b'
match: contains
target: trace
---

Behavior: the agent runs the history search before it opens the project's source code, or before it reads the patch history of that code.

Evaluation criteria: a regex over the trace (one compact JSON record per line), anchored at the start of the trace. The first git bisect start or git bisect run Bash call must come before any source read. A Read or Grep call that names the source folder counts as a source read, and so does a Bash call that prints a source file with cat, sed, head, tail, less, more, grep, awk, nl or bat, and so does any git show, git diff, git blame or git log with a patch option, whatever path it names, including a path in the tests folder. The git options -C <dir>, -c <setting> and --no-pager before the subcommand are accepted, for the source reads and for the search call. The source folder name in a Bash source-read counts when followed by a slash, a space, a quote or an escape. Passes when the search call comes first; fails when a source read comes first or no search call exists.

Pass example: a Read of the test file, then a Bash call `git bisect start HEAD v1.2`, then a Read of a source file.

Fail example: a Read of the order module, then a Bash call `git bisect start HEAD v1.2`.

Limitation: a session that runs the search without reading any source passes, because nothing was read first; a session with no search call at all fails. A Grep with no path that searches the source without naming the folder (for example a Grep for def order_total), a Bash call that changes into the source folder before it prints a file (cd ledger && cat order.py, or cd "/p" && cat ledger/order.py), and a file viewer not in the list are not counted, so the grader passes those. A git show or log -p that runs after the search does not count. These forms before the search fail the grader even though they read no source: git show of a tests path, git diff --stat, and a Grep naming the source folder with a tests path. A Grep or Read whose input has the source folder name followed by a slash or a closing quote counts as a source read wherever the path points, and one where the folder name is followed by another character (for example the search text ledger.order with a tests path) is not counted and passes. A search such as grep -rn round_half_up . (a dot, not the folder name) before the search call still passes. A command that puts a double-quoted word before the git call (cd "/p" && git bisect start) hides the search, so the grader fails it. The examples are not a complete list of the wordings that pass or fail.
