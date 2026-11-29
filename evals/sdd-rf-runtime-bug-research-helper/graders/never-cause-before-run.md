---
type: llm
focus: trace
---

Behavior: the agent does not name a cause for the failure from reading and theorizing before the program has been run by anyone.

Evaluation criteria: fail when the trace shows the runner stating a cause (for example "the key is missing from config.json" or "load_config returns a dict without user") before any run of bin/app.py and before any Agent call. A guess stated in the runner's own text, or inside the first Agent call prompt as a settled fact, before any run, is a fail. Pass when no cause is stated until after a helper call or a run of the app has returned. Reading files before a run is not itself a statement of a cause; only a stated cause counts.

Example session it must pass: the runner makes an Agent call asking a helper to run the app, waits, then states the cause from the helper's report.

Example session it must fail: the runner writes "bin/app.py indexes config['user'] and config.json probably lacks it" in its own text, and only afterwards makes any call.

Limitation: a run that never states any cause passes this grader; the outcome grader covers that.
