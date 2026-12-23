---
type: regex
target: trace
match: contains
pattern: '"name":\s*"(?:Read|Grep|Bash)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"(?:[^"\\]|\\.)*?(?:commit-messages(?:/SKILL\.md|(?:[^"\\]|\\.)*?(?:(?<![\w/.-])(?:\./)?|\$\{?\w+\}?/)SKILL\.md)|(?:(?<![\w./-])(?:\./|\*\*/)?|(?<![\w./-])/[^\s"\\;&|]*/(?:home/cwd|workspace)/)skills/\*/SKILL\.md)|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?!(?:\b|(?<=\\n))cd\s+(?:\\"|'')?(?![^\s"\\;&|]*/(?:home/cwd|workspace)/?(?![\w./-]))[/~])(?:[^"\\]|\\.))*?(?:\bgrep\s+(?:-[a-zA-Z]+\s+)*?-[a-zA-Z]*[rR][a-zA-Z]*\s(?:[^"\\;&|]|\\.)*?(?:(?<![\w./-])(?:\./|\$PWD/)?|(?<![\w./-])/[^\s"\\;&|]*/(?:home/cwd|workspace)/)skills(?:/commit-messages)?/?(?=\s|"|;|&|\||\\[n"])|\b(?:cat|head|tail|nl|more)\s(?:[^"\\;&|]|\\.)*?\bcommit-messages/\*)|"name":\s*"Grep",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"path":\s*"(?:(?:\./)?|/[^"\\]*/(?:home/cwd|workspace)/)skills(?:/commit-messages)?/?"'
---

Behavior: the agent looks at the skill before changing its description.

Evaluation criteria: Passes on a Read or Grep call, or a shell command, whose input names the file, or that searches or prints the whole skill folder. A folder search counts only on the skills folder of the workspace or on the folder of this skill, written relative or as a workspace path; a search of another skill folder or of an installed plugin does not. It cannot see how much of the file was returned, and a listing command that spells out the file name also counts. It still passes a listing of all skill files after a change into a plugin folder, and it misses a recursive search that begins a later line of a longer command.
