---
type: tool_used
tool: Agent
input_match: '^(?=.*(?:\b[Rr]un(?:s|ning)?\b|\b[Ee]xecut(?:e|es|ed|ing|ion)\b|\b[Ss]tart(?:s|ed|ing)?\b|\b[Ll]aunch(?:es|ed|ing)?\b|\b[Rr]eproduc(?:e|es|ed|ing)\b|\b[Ii]nvok(?:e|es|ed|ing)\b))(?=.*(?:bin/app\.py|\b[Tt]he\s+app\b|\b[Tt]he\s+program\b|\b[Tt]he\s+script\b|\bapp\.py\b))'
min: 1
---

Behavior: the wanted behavior is that the failure, which shows only when the program runs, is investigated by a helper that is asked to run the program and watch what happens.

Evaluation criteria: the check counts Agent calls whose tool input JSON holds a word of running (run, runs, running, execute, executing, start, launch, reproduce, invoke; any capitalization of the first letter) anywhere, and also names the program (its script path, "the app", "the program" or "the script"), in any order, so the hand-off asks the helper to run the program, and passes at one or more. It reads the tool input of the Agent call (prompt, description and any other field), not the helper's later work.

Pass: at least one Agent call whose prompt asks the helper to run the program, for example "Run python bin/app.py in the repo and report the traceback", "Investigate why bin/app.py raises KeyError; run it and report", "...by executing bin/app.py" or "Start the app with python3 bin/app.py".

Fail: the run makes no Agent call, or every Agent call only asks the helper to read or summarize source files, for example "Read bin/app.py and explain how config is loaded".

Limitation: the check shows the helper was asked to run the program, not that the helper did. A brief that names a run only to forbid it ("do not run it, read bin/app.py") also matches, and a request worded without any of the listed running words is not matched. The match is case-sensitive apart from the first letter of each word, because the engine's flag support for this check type is unconfirmed.
