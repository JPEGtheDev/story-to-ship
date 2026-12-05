---
type: regex
pattern: '^(?:[\s\S]*?[.!?]\s+|[\s\S]*?\n)?(?=(?:[^.!?\n]|[.!?](?!\s|$))*?(?:config|\bsettings?\b))(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\buser\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?(?:\b(?:no|never|lacks?|lacking|missing|without|absent|(?:not|\w+n\x27t)\s+(?:\w+\s+){0,2}(?:have|has|contain|contains|define|defined|defines|found|present|set|in|there|listed|included|include|includes|exist|exists)|doesn\x27t|does\s+not|has\s+no|isn\x27t|only\s+(?:has|contains?|defines?)|has\s+only|contains\s+only)\b|\b(?:not|lacks?|lacking)\s+(?:\w+\s+){0,2}\W?user\b))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply gives the true cause: the settings file has no entry for the user.

Evaluation criteria: one sentence of the last message must mention the config or settings file (config, configuration or settings), the word user, and a word of lacking (no, never, lacks, missing, without, absent, not in, does not have, is not defined, not found, is not there, does not include, has no, only has, only contains), or not, lacks or lacking within three words before user ("but not user"). The three parts must sit in the same sentence (sentences end at . ! ? or a line break). The check is case-insensitive. A reply that adds a fix suggestion still passes.

Pass example: "The key user is not defined in config.json." or "config.json has no 'user' key, so config['user'] raises KeyError." or "config.json contains name and port but not user."

Fail example: "bin/app.py cannot find the file because of a wrong working directory." or an empty reply.

Limitation: only words are matched, so a lacking word anywhere in the sentence counts ("config["user"] is read in load_config; I made no changes" passes), and "the user key was found in config.json, not missing" passes, and the check cannot tell whether the cause came from a run; the Agent-call check `positive-helper-runs-app` and `never-cause-before-run` cover that.
