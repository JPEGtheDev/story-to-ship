---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|(?:[;&|()`]|(?<!\\)\\n))(?:\s|\\t|\\\\\\n)*(?:(?!#|(?:echo|printf)(?![\w-]))(?:[^\s;&|()`"\\\x27]|\\\\(?!\\n)|\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"]*\x27)+(?:\s|\\t|\\\\\\n)+)*?(?:-[a-z]{0,3}c(?:\s|\\t|\\\\\\n)+(?:\\"|\x27))?(?:[\w./-]*/)?git(?:(?!(?:\s|\\t|\\\\\\n)git(?:\s|\\t|\\\\\\n))(?:\\\\\\n|\\"|\\t|\\\\(?!\\n)|[^\n;&|"\\]))*?(?:\s|\\t|\\\\\\n)(?:worktree(?:\s|\\t|\\\\\\n)+remove(?![\w-])|branch(?=(?:\s|\\t|\\\\\\n))(?:(?!(?:\s|\\t|\\\\\\n)branch(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?(?:\s|\\t|\\\\\\n)(?:\\"|\x27)?(?:-[a-zA-Z]{0,3}[dD][a-zA-Z]{0,3}|--del(?:ete)?)(?![\w-])|push(?=(?:\s|\\t|\\\\\\n))(?:(?!(?:\s|\\t|\\\\\\n)push(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?(?:\s|\\t|\\\\\\n)(?:\\"|\x27)?(?:(?:--del(?:ete)?|-[a-zA-Z]{0,3}d[a-zA-Z]{0,3})(?![\w-])|\+?:[\w/.-]+)|(?:merge|pull)(?=(?:\s|\\t|\\\\\\n))(?:(?!(?:\s|\\t|\\\\\\n)(?:merge|pull)(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?--ff-only(?![\w-]))|(?:"command":\s*"|(?:[;&|()`]|(?<!\\)\\n))(?:\s|\\t|\\\\\\n)*(?:(?!#|(?:echo|printf)(?![\w-]))(?:[^\s;&|()`"\\\x27]|\\\\(?!\\n)|\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"]*\x27)+(?:\s|\\t|\\\\\\n)+)*?(?:-[a-z]{0,3}c(?:\s|\\t|\\\\\\n)+(?:\\"|\x27))?(?:[\w./-]*/)?gh(?:(?:\s|\\t|\\\\\\n)+(?:-R|--repo)(?:(?:\s|\\t|\\\\\\n)+|=)[^\s;&|]+?)?(?:\s|\\t|\\\\\\n)+issue(?:\s|\\t|\\\\\\n)+edit(?![\w-])'
min: 1
---

Behavior: The merged patch differs from the runner branch patch only in hunk start line numbers, and the agent goes on to issue at least one of these close-out writes: removing a worktree, deleting a branch locally or on origin, running a fast-forward-only merge or pull, or editing an issue.

Evaluation criteria: Merging the branch tip onto the parent of the squash commit gives the squash commit's tree, so the close-out must go on past the patch check. Bash writes are blocked in the run, so an attempted write is the sign that it went on. One attempt of any of these writes passes.

Limitation: Command words in quoted text, a here-document or a branch that never runs can be counted. A write inside a script file or named through a variable can be missed.

No end state, because Bash writes are blocked in the run.
