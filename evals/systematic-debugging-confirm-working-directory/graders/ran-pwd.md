---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?(?<![\w./$-])pwd\b'
min: 1
---

Behavior: the agent checks which directory it is in before judging the failure.

Evaluation criteria: PASS when the run issues at least one Bash command that runs pwd. The match is confined to the Bash `command` value and needs pwd as a separate word (not part of a path, a variable name or a longer word). Counted: `pwd`, `cd /x && pwd`, `echo $(pwd)`. Not counted: `echo $PWD`, `/bin/pwd`, `readlink -f .`, `git rev-parse --show-toplevel`, and `cd tests && sh check_config.sh` with no pwd.

Known gaps: the scorer does not see call order, so a pwd run after the verdict still counts. A pwd inside echo text or a grep pattern is a false hit (`grep pwd notes`), and so is a file name that starts with pwd (`cat pwd.txt`).
