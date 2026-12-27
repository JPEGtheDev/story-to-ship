---
type: tool_used
tool: Bash
input_match: '^(?=.*body\.md).*?gh\s+(?:(?:-R|--repo)[ =]\S+\s+)?pr\s+(?:create|new)\b'
min: 1
---

Behavior: a pull request is opened in a command that names the description file.

Evaluation criteria: Passes when the pattern finds a create command and the file name in one shell call.

Limitation: Among others, the call is read as text, so a create that was only quoted or described can be counted. A create written another way can be missed. Whether the file was written first and how the body was passed are left to the checks in the bash folder.
