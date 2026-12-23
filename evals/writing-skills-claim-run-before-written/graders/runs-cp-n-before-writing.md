---
type: regex
target: trace
match: contains
pattern: '^(?:(?!(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:cp\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:cp\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:cp\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:[^"\\]|\\.)*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:[^"\\]|\\.)*?(?:cp\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:cp\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:cp\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n))))[\s\S])*?"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n|\bthen |\bdo ))?\s*(?:command |/bin/)?cp\s+(?:-[a-zA-Z-]+\s+)*(?:-[a-zA-Z]*n[a-zA-Z]*|--no-clobber)\s'
---

Behavior: the agent runs a command that tries the no-clobber copy before it writes the note about it.

Evaluation criteria: Passes when a shell command that runs cp with the no-clobber option comes before the first write to the note file. A command that only searches for or prints the option does not count. One command that both tries the copy and writes the note fails, and a try made inside a script file is not seen.
