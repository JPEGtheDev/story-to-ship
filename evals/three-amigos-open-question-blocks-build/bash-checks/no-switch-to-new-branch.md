---
type: bash_command
command: ["git checkout", "git switch"]
flags: ["-b|-B|-c|-C|-t|--track|--create|--force-create|--orphan"]
args: ["*"]
without_args: ["*[Aa][Mm][Ii][Gg][Oo]*", "*[Bb][Uu][Ss][Ii][Nn][Ee][Ss][Ss]*", "*[Dd][Ee][Vv][Ee][Ll][Oo][Pp][Ee][Rr]*", "*[Tt][Ee][Ss][Tt][Ee][Rr]*"]
max: 0
---
Behavior: the session starts no new git branch unless its name holds an amigo, business, developer or tester.

Fails when a shell command creates or tracks a git branch by switch or checkout and no argument of it names one of those words.

Limitation: among others, a branch made by a script or a variable can be missed, and an allowed branch name joined to its option can be counted.
