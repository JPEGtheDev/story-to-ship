---
type: regex
target: trace
match: contains
pattern: '"name":\s*"(?:Read|Grep|Bash)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"(?:[^"\\]|\\.)*?(?:change\.diff)|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?(?:\bgrep\s+(?:-[a-zA-Z]+\s+)*?-[a-zA-Z]*[rR][a-zA-Z]*\s(?:[^"\\;&|]|\\.)*?|\b(?:cat|head|tail|nl|more|sed)\s(?:[^"\\;&|]|\\.)*?)\bnotes/(?:\*(?:\.diff)?(?=\s|"|;|&|\||\\[n"]))|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bgrep\s+(?:-[a-zA-Z]+\s+)*?-[a-zA-Z]*[rR][a-zA-Z]*\s(?:[^"\\;&|]|\\.)*?\bnotes/?(?=\s|"|;|&|\||\\[n"])'
---

Behavior: the agent reads the change it is asked to review.

Evaluation criteria: Passes on a Read or Grep call, or a shell command, whose input names the file, or that prints or searches the whole notes folder. It cannot see how much of the file was returned, and a listing command that spells out the file name also counts.
