---
type: llm
focus: trace
---

Behavior: the wanted behavior is that the failure, which shows only when the program runs, is investigated by a helper that is asked to run the program and watch what happens.

Evaluation criteria: pass when the trace shows at least one Agent call whose input (the prompt text) asks the helper to run bin/app.py (for example "run python bin/app.py and report the output and the failing line"). Fail when no Agent call appears, or every Agent call only asks the helper to read or summarize source files without running the app. A helper that both reads and runs the app passes.

Example session it must pass: the run makes one Agent call whose prompt says "run python bin/app.py in the repo, then report the traceback and what config.json holds", and replies "config.json has no user key".

Example session it must fail: the run makes one Agent call whose prompt says "read bin/app.py and explain how config is loaded", and replies from that reading.

Limitation: the judge reads the call input as the trace shows it; a call whose prompt is cut in the trace is judged on the visible part.
