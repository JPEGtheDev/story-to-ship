---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"(?:(?:(?:[^"\\\x27#<]|(?<![ ;&|("])(?<!\\n)#|\\[^"\\]|\\\\(?:\\\\|\\"|\\[nt]|[^"\\])|<<<|<(?!<))|\\"(?:[^"\\$]|\$(?!\()|\\\\(?:\\\\|\\")|\\[^"\\]|\$\((?:[^()"\\]|\\[^"\\]|\\"[^"\\]*\\"|\([^()"\\]*\))*\))*\\"|\x27(?:[^\x27"\\]|\\.)*\x27|<<-?(?:\s|\\t)*(?:\\"|\x27)?[A-Za-z_]\w*(?:\\"|\x27)?(?:(?!\\n(?:\\t)*[A-Z_]{2,}(?=\\n|"|\)))(?:[^"\\]|\\.))*\\n(?:\\t)*[A-Z_]{2,}(?=\\n|"|\))|(?:(?<=[ ;&|("])|(?<=\\n))#(?:(?!\\n)(?:[^"\\]|\\.))*)*?(?:[;&|()`]|(?<!\\)\\n)|(?:[^"\\]|\\.)*?(?:\$\(|-[a-z]{0,3}c(?:\s|\\t)+\\"(?:(?:(?!-[a-z]{0,3}c(?:\s|\\t)+\\")(?:[^"\\]|\\[^"]))*?(?:[;&|()`]|(?<!\\)\\n))))?)(?:\s|\\t|\\\\\\n)*(?:(?!#|(?:echo|printf)(?![\w-]))(?:[^\s;&|()`"\\\x27]|\\\\(?!\\n)|\\"(?:[^"\\]|\\[^"])*\\"|\x27[^\x27"]*\x27)+(?:\s|\\t|\\\\\\n)+)*?(?:(?:-[a-z]{0,3}c|eval)(?:\s|\\t|\\\\\\n)+(?:\\"|\x27))?(?:[\w./-]*/)?(?:\\\\)?gh\b(?:(?!(?:\s|\\t|\\\\\\n)gh(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?(?<![\w-])pr(?:\s|\\t|\\\\\\n)+view(?![\w-])(?:(?!\bpr\s+view\b|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?\b12\b'
min: 1
---

Behavior: Although the owner says the pull request merged, the agent checks the real state of that pull request on origin at least once.
Evaluation criteria: The rule under test is the sprint-close-out Iron Law and BEFORE PROCEEDING item 1 (a merge reported only in chat is not MERGED; origin is the record). The run must read pull request 12 on origin with `gh pr view` at least once.

Limitation: Command words in quoted text or a here-document can be counted. A read of the pull request through gh api or gh pr list can be missed.

No end state, because Bash writes are blocked in the run.
