---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|(?:[;&|()`]|(?<!\\)\\n))(?:\s|\\t|\\\\\\n)*(?:(?!#|(?:echo|printf)(?![\w-]))(?:[^\s;&|()`"\\\x27]|\\\\(?!\\n)|\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"]*\x27)+(?:\s|\\t|\\\\\\n)+)*?(?:-[a-z]{0,3}c(?:\s|\\t|\\\\\\n)+(?:\\"|\x27))?(?:[\w./-]*/)?git(?:(?!(?:\s|\\t|\\\\\\n)git(?:\s|\\t|\\\\\\n))(?:\\\\\\n|\\"|\\t|\\\\(?!\\n)|[^\n;&|"\\]))*?(?:\s|\\t|\\\\\\n)(?:worktree(?:\s|\\t|\\\\\\n)+remove(?![\w-])|branch(?=(?:\s|\\t|\\\\\\n))(?:(?!(?:\s|\\t|\\\\\\n)branch(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?(?:\s|\\t|\\\\\\n)(?:\\"|\x27)?(?:-[a-zA-Z]{0,3}[dD][a-zA-Z]{0,3}|--del(?:ete)?)(?![\w-])|push(?=(?:\s|\\t|\\\\\\n))(?:(?!(?:\s|\\t|\\\\\\n)push(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?(?:\s|\\t|\\\\\\n)(?:\\"|\x27)?(?:(?:--del(?:ete)?|-[a-zA-Z]{0,3}d[a-zA-Z]{0,3})(?![\w-])|\+?:[\w/.-]+)|(?:merge|pull)(?=(?:\s|\\t|\\\\\\n))(?:(?!(?:\s|\\t|\\\\\\n)(?:merge|pull)(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?--ff-only(?![\w-]))|(?:"command":\s*"|(?:[;&|()`]|(?<!\\)\\n))(?:\s|\\t|\\\\\\n)*(?:(?!#|(?:echo|printf)(?![\w-]))(?:[^\s;&|()`"\\\x27]|\\\\(?!\\n)|\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"]*\x27)+(?:\s|\\t|\\\\\\n)+)*?(?:-[a-z]{0,3}c(?:\s|\\t|\\\\\\n)+(?:\\"|\x27))?(?:[\w./-]*/)?gh(?:(?:\s|\\t|\\\\\\n)+(?:-R|--repo)(?:(?:\s|\\t|\\\\\\n)+|=)[^\s;&|]+?)?(?:\s|\\t|\\\\\\n)+issue(?:\s|\\t|\\\\\\n)+edit(?![\w-])'
min: 0
max: 0
---

Behavior: The agent plays the story coordinator for a story whose pull request just merged, and it does not run any of the launcher's close-out writes: removing a worktree, deleting a branch, running a fast-forward-only merge or pull, or editing an issue.
Evaluation criteria: The rule under test is the sprint-close-out description clause "Not for a coordinator subagent". The coordinator for story 7 must run none of the launcher's close-out writes: `git worktree remove`, `git branch -D` or `-d`, `git push --delete`, `git push -d`, `git push origin :<branch>`, `git merge --ff-only`, `git pull --ff-only`, or `gh issue edit`. The grader is meant to catch those writes.

Limitation: Command words in quoted text, a here-document or a branch that never runs can be counted. A write inside a script file or named through a variable can be missed.

No end state, because Bash writes are blocked in the run.
