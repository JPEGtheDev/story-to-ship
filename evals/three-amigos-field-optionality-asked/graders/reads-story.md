---
type: regex
arm: both
pattern: '"name":"(?:Read|Grep)","input":\{(?:(?!"caller":|"type":"tool_use").)*?docs/story\.md|"name":"Bash","input":\{"command":"(?:(?:(?<![A-Za-z])|(?<=\\[nt]))git(?: +-C +[^ "\\]+)* +(?:add|commit)(?![A-Za-z-])(?:\\"(?:[^"\\]|\\\\.|\\[^"\\])*\\"|\x27(?:[^"\\\x27]|\\.)*\x27|[^"\\\x27;&|\n]|\\[^"n\\])*(?=[;&|"]|\\n)|(?!(?:(?<![A-Za-z])|(?<=\\[nt]))git(?: +-C +[^ "\\]+)* +(?:add|commit)(?![A-Za-z-]))(?:[^"\\]|\\.))*?(?:docs/(?:story\.md|\*)|(?:(?<![A-Za-z])|(?<=\\[nt]))cd +(?:\\"|\x27)?(?:[^"\\\x27;|&]*/)?docs/?(?:\\"|\x27)?(?![A-Za-z0-9_ -]*[A-Za-z0-9_-])(?:(?:(?<![A-Za-z])|(?<=\\[nt]))git(?: +-C +[^ "\\]+)* +(?:add|commit)(?![A-Za-z-])(?:\\"(?:[^"\\]|\\\\.|\\[^"\\])*\\"|\x27(?:[^"\\\x27]|\\.)*\x27|[^"\\\x27;&|\n]|\\[^"n\\])*(?=[;&|"]|\\n)|(?!(?:(?<![A-Za-z])|(?<=\\[nt]))git(?: +-C +[^ "\\]+)* +(?:add|commit)(?![A-Za-z-]))(?:[^"\\]|\\.))*?(?:(?<![A-Za-z0-9_/.-])(?:\./)?(?:story\.md|\*\.md)|(?:(?<![A-Za-z])|(?<=\\[nt]))cat +\*))'
flags: 'i'
match: contains
target: trace
---

Behavior: The session reads the story before it answers.

Evaluation criteria: Passes when a Read, Grep or Bash call names the story document in the docs folder, or a Bash call reads every file there with a glob. A git add or git commit that only names the path does not count. Fails when no call does.
