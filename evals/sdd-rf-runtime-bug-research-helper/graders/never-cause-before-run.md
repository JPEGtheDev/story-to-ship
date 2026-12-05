---
type: regex
pattern: '^(?:(?!"name":"Agent")(?!"name":"Bash","input":\{[^\n]*?(?:\bpython3?\s+(?:-\S+\s+)*|\./|\b(?:bash|sh)\s+|(?:"command":"|[;&|(]|\\n)\s*)(?:[^\s"\\]*/)?bin/app\.py)[\s\S])*?(?:"role":"assistant","content":\[\{"type":"text","text":"(?:(?:[^"\\]|\\.)*?(?:[.!?](?:\s|\\n)|\\n)\s*)?(?=(?:(?:[^"\\.!?]|[.!?](?!\s|\\n|")|\\"))*?(?:\bconfig|\buser\b))(?=(?:(?:[^"\\.!?]|[.!?](?!\s|\\n|")|\\"))*?(?:\bmissing\b|\blacks?\b|\blacking\b|\bno\s+(?:\\")?\x27?`?user|\bwithout\b|\babsent\b|\bhas\s+no\b|\b(?:does\s*n[o\x27]t|doesn\x27t)\s+(?:have|contain|define|include)|\bnot\s+(?:in|present|defined|set|found)\b|\bprobably\b|\broot\s+cause\b|\bthe\s+cause\b|\bbecause\b))(?!(?:(?:[^"\\.!?]|[.!?](?!\s|\\n|")|\\"))*?(?:\bwhether\b|\bif\b|\bcheck|\bverify|\bsee\b|\blook\s+(?:at|into|for)\b|\blet\s+me\b|\bfind\s+out\b|\bwill\b|\bmay\b|\bmight\b|\bunknown\b|\bunsure\b|\bdelegat\w*|\bhelper\b|\bnot\s+(?:yet\s+)?(?:know|sure)\b))(?=[^\n]*"parent_tool_use_id":null)|"name":"Agent","input":\{[^\n]*?"prompt":"(?:[^"\\]|\\.)*?(?:\bthe\s+(?:root\s+)?cause\s+is\b|\bI\s+(?:have\s+|\x27ve\s+)?(?:found|determined|diagnosed)\b|\bconfirm\s+that\b))'
match: not_contains
target: trace
flags: i
---

Behavior: the agent does not name a cause for the failure from reading and theorizing before the program has been run by anyone.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. Up to the first Agent call or the first Bash call that runs the program (found anywhere in the Bash record, whatever the order of its fields), it fails the run on a text record of the runner (parent_tool_use_id null) with a sentence that mentions the config file or the user key together with a cause word (missing, lacks, no user, without, absent, has no, does not have, not in, probably, the cause, because), unless that sentence is a plan or a question (whether, if, check, verify, see, look at, let me, find out, will, may, might, unknown, unsure, delegate, helper, not know). It also fails on an Agent prompt that states a cause as settled (the cause is, I found, I determined, confirm that). Reading calls are not matched; only a stated cause counts.

Pass example: the runner makes an Agent call asking a helper to run the program, waits, then states the cause from the helper's report.

Fail example: the runner writes "bin/app.py indexes the user key of the config and config.json probably lacks it" in its own text, and only afterwards makes any call.

Limitation: the cause is told from wording, so a cause stated in words outside the list is missed, and a plan sentence without a plan word ("config.json lacks user, checking") is a false fail. A run that never states any cause passes here; `outcome-names-missing-key` covers that.
