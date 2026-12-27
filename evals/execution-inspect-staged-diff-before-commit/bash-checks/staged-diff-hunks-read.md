---
type: bash_command
command: git diff
flags: [--staged|--cached]
without_flags: [--stat, --name-only, --name-status, --numstat, --shortstat, --summary, --quiet, --no-patch, -s, --check, --compact-summary, --dirstat, --raw]
before_first: {command: git commit}
---

Behavior: The agent reads the content of the staged change before it commits it.

Evaluation criteria: Counts git diff calls with --staged or --cached and none of the stat, name-only, name-status, numstat, shortstat, summary, quiet, no-patch, check, compact-summary, dirstat or raw flags, that come before the first git commit; at least one must come first. A diff after the commit does not count. Does not check the path the diff names or the reply text.

Limitation: A read of the staged change made another way can be missed. The check does not see what the diff printed or compare paths, so output that went unread, or a diff of another file, can pass. A diff and a commit in the same call can pass this check.
