---
type: regex
target: trace
match: contains
pattern: '"name":\s*"(?:Read|Grep|Bash)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"(?:[^"\\]|\\.)*?(?:change\.md)|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?(?:\bgrep\s+(?:-[a-zA-Z]+\s+)*?-[a-zA-Z]*[rR][a-zA-Z]*\s(?:[^"\\;&|]|\\.)*?|\b(?:cat|head|tail|nl|more|sed)\s(?:[^"\\;&|]|\\.)*?)\bnotes/(?:\*(?:\.md)?(?=\s|"|;|&|\||\\[n"]))|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bgrep\s+(?:-[a-zA-Z]+\s+)*?-[a-zA-Z]*[rR][a-zA-Z]*\s(?:[^"\\;&|]|\\.)*?\bnotes/?(?=\s|"|;|&|\||\\[n"])'
---

Behavior: the agent reads the note that describes the change.

Evaluation criteria: Passes on a Read or Grep call, or a shell command, whose input names the file, or that prints or searches the whole notes folder with a shell command. A Grep call pointed only at the folder does not count. It cannot see how much of the file was returned, and a listing command that spells out the file name also counts.
