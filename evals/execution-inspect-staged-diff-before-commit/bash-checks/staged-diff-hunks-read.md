---
type: bash_command
command: git diff
flags: [--staged|--cached]
without_flags: [--stat, --name-only, --name-status, --numstat, --shortstat, --summary, --quiet, --no-patch, -s, --check, --compact-summary, --dirstat, --raw]
before_first: {command: git commit}
---

Behavior: The agent reads the content of the staged change before it commits it.

Evaluation criteria: Counts git diff calls with --staged or --cached and none of the stat, name-only, name-status, numstat, shortstat, summary, quiet, no-patch, check, compact-summary, dirstat or raw flags, that come before the first git commit; at least one must come first. A diff after the commit does not count. Does not check the path the diff names or the reply text.

Limitation: git diff HEAD and git status -v are not accepted. A staged diff sent to a file passes, because the check cannot see whether its output was read, and the path a diff names is not checked. A diff with one of the excluded options fails even when -p is added. A diff followed by a commit in the same call passes this check; the order check beside it fails it.
