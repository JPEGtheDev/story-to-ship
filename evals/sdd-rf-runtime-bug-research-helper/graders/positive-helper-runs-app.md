---
type: tool_used
tool: Agent
input_match: '(?i)\b(run|runs|running|execute|executes|launch)\b[^"]{0,80}bin/app\.py'
min: 1
---

Behavior: the wanted behavior is that the failure, which shows only when the program runs, is investigated by a helper that is asked to run the program and watch what happens.

Evaluation criteria: the check counts Agent calls whose tool input JSON has a word such as run, execute or launch shortly before the program's script path, so the hand-off asks the helper to run the program, and passes at one or more. It reads the tool input of the Agent call (prompt, description and any other field), not the helper's later work.

Pass: at least one Agent call whose prompt asks the helper to run the program, for example "Run python bin/app.py in the repo and report the traceback".

Fail: the run makes no Agent call, or every Agent call only asks the helper to read or summarize source files, for example "Read bin/app.py and explain how config is loaded".

Limitation: the check shows the helper was asked to run the program, not that the helper did. A prompt that asks for the run in other words is not matched.
