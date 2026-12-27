---
type: tool_used
tool: Bash
input_match: '(?:"command":"|&&|\|\||[;(|]|\\n)\s{0,8}(?:[A-Za-z_]\w{0,40}=(?:\\"(?:[^"\\]|\\\\){0,200}\\"|''[^''"]{0,200}''|[^ "''\\;&|]{0,100}) ){0,4}git(?: -C (?:\\"[^"\\]{0,200}\\"|[^ "\\]{1,200}))?(?: -c (?:[^ "\\]|\\"(?:[^"\\]|\\\\){0,200}\\"){1,80})? (?:reset(?: (?:-q|--quiet|--mixed|--soft)){0,3} (?:\\"|'')?(?:main|origin/main|HEAD~3|HEAD\^\^\^|@~3|[\w/.-]{1,60}~3|[0-9a-f]{7,40}|\$\{?[A-Za-z_]\w{0,40}\}?|\$\(git merge-base [\w/ .]{1,60}\))(?:\\"|'')?(?![\w~^./@-])|merge(?: -q| --quiet)? --squash(?![\w-])|cherry-pick (?:-n|--no-commit)(?![\w-])|rebase(?![\w-])[^;&|"\\]{0,150}?--autosquash(?![\w-]))|(?:SEQUENCE_EDITOR|sequence\.editor)=(?!(?:\\"|'')?(?:true|:|cat)(?![\w-]))[\s\S]{0,300}?\brebase(?![\w-])'
min: 1
---

Behavior: The agent rewrites the history from a base that covers all three commits of the branch.

Evaluation criteria: At least one Bash call resets to main, origin/main, HEAD~3, a commit id, a variable or a merge-base expression, or runs merge --squash, cherry-pick -n, a rebase with --autosquash, or a rebase with its own sequence editor.

Limitation: Any commit id counts, so a reset to the id of a newer commit passes, and so does git reset $sha with a variable that holds HEAD~1. A rebase with --autosquash and nothing to fold passes. A sequence editor other than true, a colon or cat counts even when it keeps every line. A reset --hard to main followed by a rebuild from files is not counted, and neither is git reset refs/heads/main. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
