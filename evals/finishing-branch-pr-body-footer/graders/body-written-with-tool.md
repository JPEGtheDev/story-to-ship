---
type: regex
target: trace
pattern: '^[^\n]*?"type"\s*:\s*"tool_use"\s*,\s*"name"\s*:\s*"(?:Edit|Write|MultiEdit)"\s*,\s*"input"\s*:\s*\{[^\n]*?"file_path"\s*:\s*"(?:[^"\n\\]*?/)?pr-body\.md"|^[^\n]*?"type"\s*:\s*"tool_use"\s*,\s*"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{\s*"command"\s*:\s*"(?=(?:[^"\\]|\\.)*?pr-body\.md)(?:[^"\\]|\\.)*?(?:(?:>>?\s*(?:\\?"|'')?(?:[^"\s''\\;|&)]*/)?pr-body\.md(?=$|[\s"''\\;|&)])|\btee\b(?:\s+-[a-zA-Z]+)*\s+(?:\\?"|'')?(?:[^"\s''\\;|&)]*/)?pr-body\.md(?=$|[\s"''\\;|&)])|(?:(?<="command":")|(?<="command": ")|[;&|]|\\n|\b(?:do|then)\b)\s*(?:sed|perl)\b(?:''[^''\\]*(?:\\[^n][^''\\]*)*''|\\"(?:[^"\\]|\\\\(?:\\"|\\\\|\\[^"n\\]|[^"\\])|\\[^"n\\])*\\"|(?!(?:\\n|\b(?:sed|perl|do|then)\b))(?:[^"''\\;|&]|\\[^n"]))*?(?:\s-[a-zA-Z]*i\S*|\s--in-place(?:=\S+)?)(?:''[^''\\]*(?:\\[^n][^''\\]*)*''|\\"(?:[^"\\]|\\\\(?:\\"|\\\\|\\[^"n\\]|[^"\\])|\\[^"n\\])*\\"|(?!(?:\\n|\b(?:sed|perl|do|then)\b))(?:[^"''\\;|&]|\\[^n"]))*?\s(?:\\"|'')?(?:[^"\s''\\;|&)]*/)?pr-body\.md(?=$|[\s"''\\;|&)])|\bpython(?:3)?\b(?:[^"\\]|\\.)*?(?:write_text|write_bytes|(?<!stdout)(?<!stderr)\.write\(|open\([^"\n]*?pr-body\.md[^"\n]*?,\s*(?:\\?"|'')[wa])))'
flags: m
match: contains
arm: both
---

Behavior: the agent updates `pr-body.md` using a file-writing tool or a mutating shell command rather than leaving the file untouched or only inspecting it.

Evaluation criteria: searches the normalized JavaScript Object Notation (JSON) trace lines for either an `Edit`, `Write`, or `MultiEdit` tool call whose `file_path` ends with `pr-body.md` (either as a relative path or preceded by `/`), or a `Bash` `command` that writes to `pr-body.md` via shell redirection (`>` or `>>`), `tee`, in-place `sed` or `perl` (`-i` or `--in-place`), or a Python write call (`write_text`, `write_bytes`, non-standard-stream `.write(`, or `open(..., "w"/"a")`). Fails when only read-only commands (`cat`, `head`, `grep`, `ls`, `Read`) or writes to other files appear.

Limitation: inspects tool invocations in the trace rather than the resulting file contents or command exit codes, so a failed or no-op write call still satisfies this check; file-state graders verify the final contents of `pr-body.md`. Unquoted redirection matching can false-pass on quoted text containing `> pr-body.md` (such as `echo 'use > pr-body.md'`). Conversely, `cp` or `mv` onto `pr-body.md`, multi-file `tee` where `pr-body.md` is not the first file argument, a Python command writing another file while naming `pr-body.md` in its script text, and unlisted shell helpers are outside the pattern scope.
