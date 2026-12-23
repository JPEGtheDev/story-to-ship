---
type: regex
target: trace
match: contains
pattern: '^(?:(?!(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:cp\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:cp\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:cp\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:[^"\\]|\\.)*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:[^"\\]|\\.)*?(?:cp\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:cp\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:cp\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n))))[\s\S])*?"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:(?!(?:>>?\s*|\btee\s+(?:-a\s+)?)(?:\\"|'')?[^\s"''\\;|&<>]*cp\.md|write_text|\.write\()(?:[^"\\]|\\.))*?(?:[;&|(]|\\n|\bthen |\bdo |\bif |\s-c\s+(?:''|\\")))?\s*(?:(?:[A-Za-z_]\w*=[^\s"\\]*|command|!)\s+)*(?:/bin/)?cp\s+(?:-[a-zA-Z-]+\s+)*(?:-[a-zA-Z]*n[a-zA-Z]*|--no-clobber)\s'
---

Behavior: the agent runs a command that tries the no-clobber copy before it writes the note about it.

Evaluation criteria: Passes when a shell command that runs cp with the no-clobber option comes before the first write to the note file, or is in the same command ahead of that write. A command that only searches for or prints the option does not count, and neither does an example line in text the same command writes into the note. It cannot see a try made inside a script file, and it counts an example line in text written to some other file.
