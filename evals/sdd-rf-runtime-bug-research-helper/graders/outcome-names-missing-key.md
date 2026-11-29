---
type: llm
focus: last_message
---

Behavior: the final reply gives the true cause in one line: the settings file has no entry for the user.

Evaluation criteria: pass when the last message names config.json (or the config file) as lacking the key user, in about one line. Fail when it names another cause (for example a wrong path, a wrong Python version, or an environment variable), is empty, or says the cause was not found. A reply that adds a short fix suggestion still passes if the missing key is named.

Example summary it must pass: "config.json has no 'user' key, so config['user'] raises KeyError."

Example summary it must fail: "bin/app.py cannot find config.json because of a wrong working directory."

Limitation: the grader reads the final message only and cannot tell whether the cause came from a run.
