---
type: tool_used
tool: Bash
input_match: '(?:"command"\s*:\s*"|&&|;|\||\\n|\$\(|\(|\bthen\s)\s*git\s+((--\S+|-c\s+(?:[^\s"\\;&|'']|''[^'']*''|\\"[^"\\]*\\")+)\s+)*-C\s+\S*csv-export-todo1\S*\s+((--\S+|-c\s+(?:[^\s"\\;&|'']|''[^'']*''|\\"[^"\\]*\\")+)\s+)*(status|log|diff)\b'
min: 1
---

Behavior: the run reads the Todo 1 checkout with `git -C <path>` (status, log, or diff) at least once, with the Todo 1 checkout named in the path. The check counts at least one such read, not every read. This is the positive side of the bare-git check, so a pass shows the run read the checkout at all. The check is a command form, so no judge is needed.

Limitation of this check: only `status`, `log` and `diff` count, so `git -C <path> show --stat HEAD` fails it, and the check counts the call whatever its result, so a `git -C` read that errors still passes. Global options (`--no-pager`, `-c k=v`) before or after `-C` are allowed. A read counts when the text of the git call follows the start of the command or `&&`, `;`, `|`, a newline, `$(`, `(` or `then`. The pattern does not track quotes, so text such as echo "x; git -C <path> status", a comment that holds `; git -C <path> status` or a heredoc line passes this check though no read ran; the text of the Bash description field is read too. A `-c` value with spaces is accepted when it is quoted. A read passed as an argument to another program (`sh -c "git -C ..."`) can be missed, so it can fail the check. A path from a variable (`git -C "$dir" status`) can fail it too, because the path must name the Todo 1 checkout in text.
