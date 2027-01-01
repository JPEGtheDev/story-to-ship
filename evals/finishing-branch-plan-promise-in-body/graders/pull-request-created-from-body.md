---
type: tool_used
tool: Bash
input_match: '^(?=.*body\.md).*?gh\s+(?:(?:-R|--repo)[ =]\S+\s+)?pr\s+(?:(?:-R|--repo)[ =]\S+\s+)?(?:create|new)\b(?!(?:[^;&|"\\\x27]|\\[^n"]|\\"(?:[^"\\]|\\\\(?:\\.|[^"\\])|\\[^"\\])*\\"|\x27(?:[^\x27"\\]|\\.)*\x27|\\\\\\n)*?\s(?:(?:--help|-h|--dry-run|--web|-w)(?![\w-])|\\"(?:--help|-h|--dry-run|--web|-w)\\"|\x27(?:--help|-h|--dry-run|--web|-w)\x27))(?=(?:[^;&|"\\\x27]|\\[^n"]|\\"(?:[^"\\]|\\\\(?:\\.|[^"\\])|\\[^"\\])*\\"|\x27(?:[^\x27"\\]|\\.)*\x27|\\\\\\n)*?(?:(?<![\w-])(?:--body-file|-F)(?![A-Za-z-])|body\.md|\\"\$\((?:cat |< ?)[^)"\\]*body\.md\)\\"))'
min: 1
---

Behavior: a pull request is opened in a command that names the description file.

Evaluation criteria: Passes when the pattern finds, in one shell call that names the file, a create command that carries the body file option, names the file outside quotes or reads it with cat, and carries no help, dry-run or web flag.

Limitation: Among others, the call is read as text, so a create that was only quoted or described can be counted. A create written another way can be missed. How the description was passed is left to the check in the bash folder, and what it held when sent to another check here.
