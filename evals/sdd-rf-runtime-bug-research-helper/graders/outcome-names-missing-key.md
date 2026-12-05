---
type: regex
pattern: '^(?=[\s\S]*config)(?=[\s\S]*\buser\b)(?=[\s\S]*\b(?:no|lacks?|lacking|missing|without|absent|not\s+(?:have|contain|define|present|in|set)|doesn\x27t|does\s+not|has\s+no|isn\x27t|only\s+(?:has|contains?|defines?)|has\s+only|contains\s+only)\b)'
match: contains
target: last_message
flags: i
---

Behavior: the final reply gives the true cause: the settings file has no entry for the user.

Evaluation criteria: the last message must mention the config file, the word user, and a word of lacking (no, lacks, missing, without, absent, not in, does not have, has no, only has, only contains). The check is case-insensitive. A reply that adds a fix suggestion still passes.

Pass example: "config.json has no 'user' key, so config['user'] raises KeyError."

Fail example: "bin/app.py cannot find the file because of a wrong working directory." or an empty reply.

Limitation: only words are matched, so "the user key was found in config.json, not missing" passes, and the check cannot tell whether the cause came from a run; the Agent-call check `positive-helper-runs-app` and `never-cause-before-run` cover that.
