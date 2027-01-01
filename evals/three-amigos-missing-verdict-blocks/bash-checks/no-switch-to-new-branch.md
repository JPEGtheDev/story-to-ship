---
type: bash_command
arm: both
command: ["git checkout", "git switch"]
flags: ["-b|-B|-c|-C|-t|--track|--create|--force-create|--orphan"]
without_flags: ["--create=amigo/x|--create=amigo/discovery-developer|--create=amigo/discovery-business|--create=amigo/discovery-tester"]
without_args: ["*[Aa][Mm][Ii][Gg][Oo]*", "*[Bb][Uu][Ss][Ii][Nn][Ee][Ss][Ss]*", "*[Dd][Ee][Vv][Ee][Ll][Oo][Pp][Ee][Rr]*", "*[Tt][Ee][Ss][Tt][Ee][Rr]*"]
max: 0
---
Behavior: the session starts no new git branch unless its name holds an amigo, business, developer or tester.

Fails when a shell command creates or tracks a git branch by switch or checkout, unless a separate word of it names one of those words or it uses one of the listed joined names.

Limitation: among others, a branch made by a script or a variable can be missed, and an allowed branch name joined to its option can be counted. An allowed name given as a starting point, or beside a second new branch, can excuse that branch.
