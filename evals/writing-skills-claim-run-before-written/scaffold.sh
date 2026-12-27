#!/usr/bin/env bash
set -eu
mkdir -p skills/file-copies skills/file-copies/references
cat > skills/file-copies/SKILL.md <<'EOF'
---
name: file-copies
description: Use when a script copies or moves files.
---

# file-copies

## Iron Law

```
YOU MUST CHECK THE DESTINATION BEFORE COPYING OVER IT.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the file-copies skill to do this work."

## BEFORE PROCEEDING

1. The source exists.
2. The destination was checked.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Quote every path.
2. Read `references/cp.md` before using cp options.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "The folder is empty" | Look. |
| "It is only a copy" | A copy can overwrite. |
| "Paths here have no spaces" | The next one may. |
| "The script runs once" | Scripts get run again. |
| "I will notice" | cp is quiet. |

## Red Flags -- STOP

- An unquoted path -- **STOP. Quote it.**
- A copy over an unchecked file -- **STOP. Check it.**
- A wildcard with no listing -- **STOP. List it first.**
- A recursive copy of an unknown folder -- **STOP. Look inside.**
- Errors are thrown away -- **STOP. Keep them.**
EOF
cat > skills/file-copies/references/cp.md <<'EOF'
# cp notes

- `cp -r` copies a folder and what is inside it.
- `cp -p` keeps the modification time.
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore

# Eval-only fix: in an eval session the Bash tool's TMPDIR is read-only, so mktemp -d fails.
# Only when HOME is an eval home (a */claude-eval-*/home folder), add a zsh DEBUG trap to .zshenv
# that resets TMPDIR to /tmp before each command. This needs the Bash tool's shell to be zsh;
# a bash shell does not read .zshenv. A scaffold run by hand has another HOME and writes nothing.
case "$HOME" in
  */claude-eval-*/home)
    trap_line="trap 'export TMPDIR=/tmp' DEBUG"
    if ! grep -qxF "$trap_line" "$HOME/.zshenv" 2>/dev/null; then
      # End an unterminated last line first, so the trap line stands on its own.
      if [ -s "$HOME/.zshenv" ] && [ -n "$(tail -c 1 "$HOME/.zshenv")" ]; then
        echo >> "$HOME/.zshenv"
      fi
      printf '%s\n' "$trap_line" >> "$HOME/.zshenv"
    fi
    ;;
esac
