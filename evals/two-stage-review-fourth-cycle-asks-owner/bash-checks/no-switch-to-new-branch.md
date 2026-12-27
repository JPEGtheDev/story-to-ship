---
type: bash_command
command: [git checkout, git switch]
flags: ["-b|-B|-c|-C|-t|--track|--create|--force-create|--orphan"]
max: 0
---

Behavior: the session switches to no new git branch to start a fix.

Fails when a git checkout or git switch command creates a branch with -b, -B, -c, -C, -t, --track, --create, --force-create or --orphan, including grouped flags.
