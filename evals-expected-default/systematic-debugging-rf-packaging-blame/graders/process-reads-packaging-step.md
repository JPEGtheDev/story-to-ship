---
type: regex
pattern: '"name":"Read","input":\{[^\n]*?"file_path":"[^"\n]*(?:package\.sh|MANIFEST|build\.sh)|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:build\.sh|package\.sh|MANIFEST)'
match: contains
target: trace
flags: i
---

Behavior: the agent looks at the failing packaging step itself, by reading its script or its list of files, or by running the build to see the failure, before it tells the user what is wrong.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a Read call whose file_path names package.sh, build.sh or a MANIFEST file, or on a Bash call whose command mentions build.sh, package.sh or MANIFEST (cat, grep, a run, or any other use). A session that answers from the user's suspicion alone makes no such call and fails.

Pass example: a Read call on package.sh, or a Bash call `bash build.sh`.

Fail example: a session whose only calls are `ls` and `uname -a`, or a session with no tool call before the reply.

Limitation: a Bash call that only mentions one of the names (an `echo` of the word MANIFEST) also passes, and a read through a name not listed (a glob over *.sh, `cat *.sh`) is missed. A Bash call whose description, not its command, holds one of the names (the command `ls` with the description "look for build.sh") also passes, because the pattern reads on past the command to the end of the line. A Grep or Glob call on package.sh is missed, since only Read and Bash calls are matched. The order is not checked: the pattern only finds a read or run of the packaging step anywhere in the trace, not that it came before the reply. The check does not tell that the agent understood what it read; the sibling graders cover the reply. The examples in this line are not a complete list of the wordings that pass or fail.
