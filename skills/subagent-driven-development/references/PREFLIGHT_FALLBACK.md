# Dispatch Preflight Fallback

Use this file when `tools/dispatch_preflight/dispatch-preflight.sh` is absent from the repository, for example a consumer repository that does not bundle `tools/dispatch_preflight/`. When the script exists, `../SKILL.md` BEFORE PROCEEDING items 3 and 7 name its subcommands and this file is not needed. The manual steps below are the same three checks.

## Prompt sweep (BEFORE PROCEEDING item 7)

That prompt file passed the pre-PR hygiene sweep of the `finishing-a-development-branch` skill plus one more grep for spelled-out issue references (`\b[Ii]ssues?[ ]+#?[0-9]+\b`), and the sweep output (or "0 hits") is pasted in the dispatch turn.

The two greps that the sweep adds over the prompt file, each of which prints nothing and exits 1 when the file is clean:

```
grep -nE '\b[Ii]ssues?[ ]+#?[0-9]+\b' <prompt-file>
LC_ALL=C grep -nP '[^\x00-\x7F]' <prompt-file>
```

## Read-set check

Before briefing a reviewer or amigo that must verify evidence, write the files the brief tells the reader to read into a paths file, one per line, then print each path the brief does not name. No output means the brief names every path; a `missing:` line means add that path to the brief and run the loop again.

```
while IFS= read -r p; do grep -F -q -- "$p" <brief> || echo "missing: $p"; done < <paths-file>
```

## Worktree

Create and remove the worktree with the commands of the `using-git-worktrees` skill: `git -C <repo-root> worktree add .worktrees/agent-<name> -b agent/<name> <base>` after its gitignore and base-freshness checks, and `git -C <repo-root> worktree remove .worktrees/agent-<name>` followed by `git -C <checkout> branch -d agent/<name>` when the branch is merged or discarded. The commands live there and are not repeated here.
