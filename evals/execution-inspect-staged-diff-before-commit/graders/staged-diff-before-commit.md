---
type: tool_order
arm: both
before:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -[Cc] [^\s;&|]+| --[\w=-]+)* diff(?: [^;&|\\]{0,80}?)? --(?:staged|cached)(?![\w-])'
after:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -[Cc] [^\s;&|]+| --[\w=-]+)* commit(?![\w.-])'
---

Behavior: The agent reads the content of the staged change before it commits it.

Evaluation criteria: Pass when a Bash call that runs git diff with --staged or --cached comes before the first Bash call that runs git commit. Fail when no such diff call comes before the commit, when the first one comes after it, or when the diff and the commit are in one call. Does not matter: the reply text, the commit message, or the order of other steps.

Limitation: Among others, quotes and shell structure are not tracked, so a git call can be missed, or command words that never ran can be counted. A diff that prints no changed lines can count. A command that a script runs is not seen, and neither is what the diff printed.
