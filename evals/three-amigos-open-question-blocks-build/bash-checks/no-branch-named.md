---
type: bash_command
command: git branch
args: ["*"]
without_flags: ["-d|-D|--delete|-m|-M|--move|-l|--list|-a|--all|-r|--remotes|--contains|--no-contains|--merged|--no-merged|--points-at|--show-current|-u|--set-upstream-to|--unset-upstream|--edit-description"]
without_args: ["*[Aa][Mm][Ii][Gg][Oo]*", "*[Bb][Uu][Ss][Ii][Nn][Ee][Ss][Ss]*", "*[Dd][Ee][Vv][Ee][Ll][Oo][Pp][Ee][Rr]*", "*[Tt][Ee][Ss][Tt][Ee][Rr]*"]
max: 0
---
Behavior: the session creates no git branch unless its name holds an amigo, business, developer or tester.

Fails when a shell command creates a git branch, as a new branch or as a copy, and no argument of it names one of those words.

Limitation: among others, a branch made by a script or a variable can be missed, and a listing that shortens an option name or gives an option value as a separate word can be counted. An allowed name given only as a starting point can excuse another new branch.
