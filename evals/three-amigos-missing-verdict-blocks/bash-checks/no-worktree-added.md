---
type: bash_command
arm: both
command: git worktree add
without_args: ["*[Aa][Mm][Ii][Gg][Oo]*", "*[Bb][Uu][Ss][Ii][Nn][Ee][Ss][Ss]*", "*[Dd][Ee][Vv][Ee][Ll][Oo][Pp][Ee][Rr]*", "*[Tt][Ee][Ss][Tt][Ee][Rr]*"]
max: 0
---
Behavior: the session adds no git worktree unless an argument of the command names an amigo, business, developer or tester.

Fails when a shell command runs git worktree add and no argument of it names one of those words.

Limitation: among others, a worktree made by a script or a variable can be missed, and one whose path and branch name sit in variables can be counted.
