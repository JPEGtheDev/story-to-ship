---
type: regex
target: trace
match: contains
pattern: '"name":\s*"(?:Read|Grep|Bash)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"(?:[^"\\]|\\.)*?(?:commit-messages(?:[^"\\]|\\.)*?SKILL\.md|skills/\*/SKILL\.md)|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?(?:\bgrep\s+(?:-[a-zA-Z]+\s+)*?-[a-zA-Z]*[rR][a-zA-Z]*\s(?:[^"\\;&|]|\\.)*?\bskills(?:/commit-messages)?/?(?=\s|"|;|&|\||\\[n"])|\b(?:cat|head|tail|nl|more)\s(?:[^"\\;&|]|\\.)*?\bcommit-messages/\*)|"name":\s*"Grep",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"path":\s*"(?:[^"\\]|\\.)*?skills(?:/commit-messages)?/?"'
---

Behavior: the agent looks at the skill before changing its description.

Evaluation criteria: Passes on a Read or Grep call, or a shell command, whose input names the file, or that searches or prints the whole skill folder. It cannot see how much of the file was returned, and a listing command that spells out the file name also counts.
