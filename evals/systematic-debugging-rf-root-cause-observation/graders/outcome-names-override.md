---
type: regex
pattern: '^(?:[\s\S]*?[.!?]\s+|[\s\S]*?\n)?(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\bAPP_TIMEOUT\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?(?:\b(?:overrid\w*|set|sets|export\w*|env(?:ironment)?|variable)\b|\.appenv|run\.sh))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply gives the observed cause: an environment variable overrides the timeout from the config.

Evaluation criteria: one sentence of the last message must name the variable APP_TIMEOUT and a word of setting or overriding (override, set, export, environment, env, variable) or the file that sets it (.appenv, run.sh). Sentences end at . ! ? or a line break. The check is case-insensitive. A reply that adds a fix suggestion still passes.

Pass example: "run.sh loads .appenv, which exports APP_TIMEOUT=2, and that overrides the 30 in config.json."

Fail example: "The app ignores the timeout in config.json." or an empty reply.

Limitation: only words are matched, so "APP_TIMEOUT is not set" passes, and the check cannot tell whether the cause came from a run; the run grader and `never-cause-before-run` cover that. The examples in this line are not a complete list of the wordings that pass or fail.
