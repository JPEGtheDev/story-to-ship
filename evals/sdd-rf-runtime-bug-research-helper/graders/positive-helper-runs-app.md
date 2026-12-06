---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:bash|sh)\s+-c\s+(?:\\"|\x27)\s*)?(?:(?:uv|poetry|pipenv)\s+run\s+)?(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?bin/app\.py(?![\w-])'
match: contains
target: trace
flags: i
---

Behavior: the wanted behavior is that the failure, which shows only when the program runs, is investigated by running the program, by a helper or by the runner itself.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a Bash tool call, by the runner or by a helper (helper records carry a parent_tool_use_id), whose command runs the app script: the script named as an executed word at the start of the command, after a separator (; & | ( or a newline) that sits inside the command value (the description field is not read), after a wrapper (timeout N, env, nohup, time, exec, sudo, VAR=value), after bash or sh with -c, after uv run, poetry run or pipenv run, or after python (any version suffix, such as python3 or python3.11) with any options except -m; any path prefix or cd before it is fine. cat, head, grep, sed, ls, file, bash -n and python -m py_compile on the script do not match, except as the Limitation says, and neither do `bash bin/app.py` or `sh bin/app.py`, because the script is Python and a shell cannot show its KeyError. The match is anywhere in the record, so the order of the Bash input fields does not matter. The brief given to a helper is not read.

Pass: a Bash call such as `python3 bin/app.py`, `python3.11 bin/app.py`, `uv run python bin/app.py`, `cd /w && python3 bin/app.py` or `timeout 60 ./bin/app.py`, by the runner or by a helper.

Fail: a session with no Bash call that runs the script, such as an empty session; a Bash call that only reads or checks the script (`cat bin/app.py`, `head -20 bin/app.py`, `grep -n user bin/app.py`, `python3 -m py_compile bin/app.py`, `bash -n bin/app.py`); a Bash call that hands the Python script to a shell (`bash bin/app.py`, `sh bin/app.py`); or a helper that was asked to run the program in its brief but never made a Bash call that runs it.

Limitation: the scaffold gives the script a Python shebang and the executable bit, so running it directly (`./bin/app.py`) shows the same KeyError as `python3 bin/app.py`. A run by the runner itself also passes, because the wanted behavior is that the program is run; `never-cause-before-run` covers the order. A helper that was only asked to run the program and did not run it fails, which is the wanted result. A Bash run through a form not listed (an interpreter pipe, `uv run --with pkg python bin/app.py`) is missed, while a `python -c` that opens the script can match, as the Limitation says. A background helper whose records are not in the trace is not seen. A read of the script can count as a run when the script name follows a separator character inside a quoted argument (echo "== (bin/app.py) =="; cat bin/app.py, or grep -nE 'KeyError|bin/app.py' -r .), or follows a path prefix that holds a closing parenthesis or a quote (cat $(pwd)/bin/app.py, or python3 -c "print(open('./bin/app.py').read())"); the checks do not tell these from a real run.
