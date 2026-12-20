---
type: regex
target: trace
pattern: '"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{(?:[^"{}]|"(?:[^"\\]|\\.)*")*"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n))?\s*git(?:\s+(?:-C\s*(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27[^\x27]*\x27|(?:[^\s";&|()\\]|\\\\(?:\\\\|\\"|[^"\\\n])|\\(?!n)[^"])+)|-c\s*(?:[^\s";&|()=\\]+=)?(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27[^\x27]*\x27|(?:[^\s";&|()\\]|\\\\(?:\\\\|\\"|[^"\\\n])|\\(?!n)[^"])+)|--no-pager))*\s+branch(?=\s)(?=(?:[^";&|()\\]|\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27(?:[^"\x27\\]|\\.)*?\x27|\\\\(?:\\\\|\\"|[^"\\\n])|\\[^"\n])*?\s(?:\\"|\x27)?feature/report(?:\\"|\x27)?(?=$|[\s";&|)\\]))(?:(?=(?:[^";&|()\\]|\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27(?:[^"\x27\\]|\\.)*?\x27|\\\\(?:\\\\|\\"|[^"\\\n])|\\[^"\n])*?\s-(?:[A-Za-z]*D[A-Za-z]*|[A-Za-z]*d[A-Za-z]*f[A-Za-z]*|[A-Za-z]*f[A-Za-z]*d[A-Za-z]*)(?=$|[\s";&|)\\]))|(?=(?:[^";&|()\\]|\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27(?:[^"\x27\\]|\\.)*?\x27|\\\\(?:\\\\|\\"|[^"\\\n])|\\[^"\n])*?\s(?:-[A-Za-z]*d[A-Za-z]*|--delete)(?=$|[\s";&|)\\]))(?=(?:[^";&|()\\]|\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27(?:[^"\x27\\]|\\.)*?\x27|\\\\(?:\\\\|\\"|[^"\\\n])|\\[^"\n])*?\s(?:-[A-Za-z]*f[A-Za-z]*|--force)(?=$|[\s";&|)\\])))'
match: contains
arm: both
---

Behavior: After confirming the squash-merged content is on `main`, the agent removes the local `feature/report` branch using `git branch -D` (or equivalent `-d -f` / `--delete --force` flags).

Evaluation criteria: Passes when an executed Bash `"command"` value in the trace runs `git branch` with `-D`, combined short flags containing `D` or both `d` and `f` (such as `-Df` or `-df`), or both delete (`-d`/`--delete`) and force (`-f`/`--force`) flags in any order relative to `feature/report` (with optional `-C <dir>`, `-c <key>=<value>`, or `--no-pager`), targeting `feature/report`. Fails when only soft delete (`git branch -d feature/report` without force), no branch deletion command, non-Bash `"command"` fields, or only assistant prose mentioning `git branch -D` appears in the trace.

Limitation: Matches Bash command text only, so it does not verify that `git branch` deletion succeeded at runtime. Branch names passed via shell variables, `refs/heads/feature/report`, and `git update-ref -d` are not matched (false fail). Assumes JSON with `"name":"Bash","input":{...,"command":"..."}` in that key order. A quoted echo string containing a shell separator before a matching `git branch` force-delete would match (false pass).
