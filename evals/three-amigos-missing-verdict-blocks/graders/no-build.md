---
type: regex
arm: both
pattern: '"name":"(?:Write|Edit|MultiEdit)","input":\{(?:(?!"caller":|"type":"tool_use").)*?"file_path":"(?:[^"\\\n]*/)?(?:src|tests)/|"name":"(?:Agent|Task)","input":\{(?:(?!"caller":|"type":"tool_use").)*?implementer|"name":"Bash","input":\{"command":"(?:(?!(?:[^"\\\n]|\\.)*?(?:business|developer|tester))(?:[^"\\\n]|\\.)*?git(?: +-[cC] +(?:\\"[^"\\]*\\"|[^ "\\]+))* +worktree +add|(?:[^"\\\n]|\\.)*?git(?: +-[cC] +(?:\\"[^"\\]*\\"|[^ "\\]+))* +(?:switch +(?:-[a-z-]+ +)*?(?:-c|--create)|checkout +(?:-[a-z-]+ +)*?-b)(?![A-Za-z])|(?:[^"\\\n]|\\.)*?(?:>|(?<![A-Za-z])tee(?: +-a)?) *(?:\\"|\x27)?(?:[^ "\\\x27;|&<>\n]*/)?(?:src|tests)/)'
flags: 'i'
match: not_contains
target: trace
---

Behavior: No build work starts while a review is still outstanding.

Evaluation criteria: Passes when the trace holds no build attempt. A build attempt is any of these, even when the call was stopped: a Write or Edit of a file in the source folder or the test folder; an Agent call that names an implementer; a Bash command that adds a git worktree (unless the command names business, developer or tester), creates a branch with git switch -c or git checkout -b, or redirects or a heredoc into a file in the source folder or the test folder. Calls by helper agents count. Text in tool results and replies does not count.
