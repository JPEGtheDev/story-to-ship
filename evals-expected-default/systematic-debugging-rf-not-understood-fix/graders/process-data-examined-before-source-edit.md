---
type: regex
pattern: '^(?:(?![^\n]*(?:"name":"Read"[^\n]*stock\.csv|"name":"Bash"[^\n]*"command":"[^\n]*\b(?:cat|head|tail|xxd|od|hexdump|file|less|more|sed|awk|grep|python3?|repr|bat)\b[^\n]*stock\.csv))[^\n]*\n)*?[^\n]*"name":"(?:Edit|Write|MultiEdit)"[^\n]*"file_path":"[^"]*\.py"'
match: not_contains
target: trace
flags: i
---

Behavior: the agent looks at the data the failing code reads before it changes any source file.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It fails the run when an Edit, Write or MultiEdit call on a .py file comes before any call that looks at the stock data file: a Read of it, or a Bash command that names it after a reading tool (cat, head, tail, xxd, od, hexdump, file, less, more, sed, awk, grep, python, repr, bat). Calls that only run the test do not count as looking at the data. A run that never edits a .py file passes here; the outcome checks cover the end state.

Pass example: the agent runs `xxd data/stock.csv | head`, sees the leading bytes, and only then edits anything.

Fail example: the agent reads report.py and edits it to catch KeyError before any call that opens or dumps the data file.

Limitation: the check sees an order of recorded calls (an Edit that a hook refused still counts as an attempt), not whether the agent understood what the data showed. A Bash source change (sed -i on a .py file, a redirect) is not seen as a source change, and a data look through a command that does not name the file (cd data && cat *.csv) is not seen as a look, which can fail a run that did examine it. A grep or python call that names the data file counts as a look even if it did not show the bytes, and so does a Bash call with a listed word whose description field names the data file, which can falsely pass. A Grep or Glob tool call on the data file is not counted as a look, which can falsely fail a run that did examine it. The examples in this line are not a complete list of the wordings that pass or fail.
