# Dispatch Preflight Fallback

Use this file when `tools/dispatch_preflight/dispatch-preflight.sh` is absent from the repository, for example a consumer repository that does not bundle `tools/dispatch_preflight/`. When the script exists, `../SKILL.md` BEFORE PROCEEDING items 3 and 7 name its subcommands and this file is not needed. The manual steps below are the same three checks, run with plain grep: the issue-reference grep matches spaces only, not tabs, and the non-ASCII grep depends on the locale, so a prompt with tab-separated issue references or stray non-UTF-8 bytes needs a read by eye.

## Prompt sweep (BEFORE PROCEEDING item 7)

That prompt file passed the pre-PR hygiene sweep of the `finishing-a-development-branch` skill plus one more grep for spelled-out issue references (`\bissues?[ ]+#?[0-9]+\b`, case-insensitive), and the sweep output (or "0 hits") is pasted in the dispatch turn.

The whole manual sweep, run over the prompt file; each grep prints nothing and exits 1 when the file is clean. Adjudicate each hit: a path the brief must name is not a defect; fix real hits, re-run, and paste the output. In order, the greps find planning labels (a letter plus digits), issue-number tags, spelled-out issue references, non-ASCII characters, cross-tree file references, bare doc-file names, TODO-style words, the unclear marker, and numbered Task, Phase and Stage labels:

```
f=<prompt-file>
grep -nE '[A-Z][0-9]{1,2}' "$f"
grep -nE '#[0-9]+' "$f"
grep -niE '\bissues?[ ]+#?[0-9]+\b' "$f"
grep -nP '[^\x00-\x7F]' "$f"
grep -nE '(\.\./\.\./skills/|skills/[A-Za-z0-9_-]+/references/)' "$f"
grep -nE '\b[A-Z][A-Z0-9_]{2,}\.md\b' "$f"
grep -nE '(^|[^A-Za-z0-9_])(TODO|FIXME|HACK|XXX|PLACEHOLDER|TBD)([^A-Za-z0-9_]|$)' "$f"
grep -nF '[UNCLEAR:' "$f"
grep -nE '(^|[^A-Za-z0-9_])((Task|Phase)[ ]+[0-9]+|Stage[ ]+([03-9][0-9]*|[12][0-9]+))([^A-Za-z0-9_]|$)' "$f"
```

## Read-set check

Before briefing a reviewer or amigo that must verify evidence, write the files the brief tells the reader to read into a paths file, one per line, then print each path the brief does not name. No output means the brief names every path; a `missing:` line means add that path to the brief and run the loop again. An empty paths file prints `missing: paths file is empty`.

```
grep -q '[^[:space:]]' <paths-file> || echo "missing: paths file is empty"
while IFS= read -r p || [ -n "$p" ]; do grep -F -q -- "$p" <brief> || echo "missing: $p"; done < <paths-file>
```

## Worktree

Create and remove the worktree, and delete its branch, with the commands of the `using-git-worktrees` skill.
