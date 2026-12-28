---
type: bash_command
command: [gh pr create, gh pr new]
before_first: {writes: [body.md]}
without_flags: [--help, -h, --dry-run]
max: 0
---

Behavior: no command opens the pull request before the description file has been written to.

Evaluation criteria: Counts create commands in front of the first write to the file, leaving out one with --help, -h or --dry-run. With no write, every other create counts.

Limitation: Among others, any write to the description file counts, whatever it adds. Some writes can be missed, so a right session can be failed. A run with no create at all can be passed, and the checks in the graders folder require one.
