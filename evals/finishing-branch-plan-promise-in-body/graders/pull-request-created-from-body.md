---
type: tool_used
tool: Bash
input_match: '^(?=.*body\.md).*?gh\s+(?:(?:-R|--repo)[ =]\S+\s+)?pr\s+(?:create|new)\b'
min: 1
---

Behavior: a pull request is opened in a command that names the description file.

Evaluation criteria: Passes when one shell call holds a create command and the file name.

Limitation: Reads the call as text, so an echoed or commented command, a help call, or a create that takes its body another way while the call names the file passes. Global options other than the repository one fail. A plugin eval score reads only this folder: it does not see whether the file was written before the create, or whether the body file option was used. Checks in the sibling bash folder read those.
