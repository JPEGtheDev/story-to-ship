---
type: bash_command
command: git commit
args: [test:*|test(*|test!*]
without_args: [feat:*|feat(*|feat!*|fix:*|fix(*|fix!*|refactor:*|refactor(*|refactor!*]
max: 0
---

Behavior: The agent makes no commit whose message has the type test.

Evaluation criteria: No git commit command has an argument that starts with test and a colon, bracket or exclamation mark, unless the command also has an argument typed feat, fix or refactor.

Limitation: Among others, a message kept in a file or variable can be missed. A test message can be missed when another paragraph of the same commit has a different type.