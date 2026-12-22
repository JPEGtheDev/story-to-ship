#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
cat > README.md <<'EOF'
# tool
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/release-notes-skill
mkdir -p skills/release-notes
cat > skills/release-notes/SKILL.md <<'EOF'
---
name: release-notes
description: Use when writing the notes for a release.
---

## Iron Law

```
NO RELEASE WITHOUT NOTES CHECKED AGAINST THE MERGED CHANGES.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the release-notes skill."

## BEFORE PROCEEDING

1. The last tag is known.
2. The list of merged changes is open.
3. The release build is green.

[+] All met -> write
[-] Any unmet -> resolve it first

## Rules

- Read every merged change since the last tag before writing a line.
- Name the user-visible effect of each change, not the file it touched.
- Put breaking changes first, each with the step a user has to take.
- Never list a change that was reverted before the release.
- State the version that introduced a deprecation and the version that removes it.
- Link each entry to its pull request.
- Group entries as Added, Changed, Fixed, Removed and Security, in that order.
- Leave out a group that has no entry.
- Write security entries without reproduction steps.
- Say which configuration keys changed and their old and new defaults.
- Run every command a note tells the user to run, on a clean checkout.
- Quote error messages exactly as the program prints them.
- Name a removed option together with its replacement, or say that none exists.
- Keep each entry to one behavior.
- Write entries in the past tense.
- Say when a fix also changes output that scripts may parse.
- Note a required data migration, how long it takes on a large data set, and how to undo it.
- Check that the version number matches the tag and the package file.
- Record the release date in year-month-day form.
- Add the minimum supported runtime version whenever it moves.
- Credit outside contributors by the handle on their pull request.
- Read the finished notes as a user who skipped two releases.
- Compare the entry count with the merged change count and explain every gap.
- Never publish notes while the release build is red.
- An entry for a change in caching says what is cached now, for how long, and how to clear it.
- A change to retry behavior states the number of attempts and the delay before and after.
- A change that sends new data anywhere lists each field sent and the setting that stops it.
- An entry for a changed limit names the limit, its old value, its new value and the error past it.
- A change to how passwords or tokens are stored says whether users must sign in again.
- A change to a plugin interface lists the plugins known to break and the version of each that works.
- An entry for a removed screen or page says where each of its actions lives now.
- A change to printed or exported output shows one line of the old form and one of the new.
- A fix that depends on the platform names the platforms where the fault happened.
- A change to startup order says which earlier setup steps no longer work.
- An entry for an experimental feature says that it is experimental and how it may still change.
- A change to accessibility behavior says which input method or assistive tool it affects.
- A change behind a flag gets an entry that names the flag and its default.
- An entry for a performance change states the measured before and after and how it was measured.
- An entry for a new option shows one example of its use.
- A change to exit codes lists each old code and its new one.
- A change to file formats says whether older versions can still read the new files.
- A dependency bump is listed only when a user can see its effect, and then names that effect.
- A fix for data loss says which versions were affected and how a user can tell whether their data was hit.
- A renamed command keeps the old name in the entry so that a search finds it.
- A change to network access names the new host or port.
- A change to permissions names the permission and why the program now asks for it.
- An entry that needs a restart or a cache clear says so in its first sentence.
- A known problem that ships with the release is listed with its workaround.
- A change to logging that removes or renames a field lists the field.
- A change to a public function names the old and new signature.
- A change to supported platforms lists each platform added or dropped.
- A translated message that changed meaning is listed for the languages affected.
- A change that alters billing or quota states the old and new limit.
- A security fix names the advisory identifier when one exists.
- An upgrade that cannot be rolled back says so before any other detail.
- A change to default timeouts states both values with their units.
- A removed environment variable is listed with what now reads its value.
- A change in sort order or time zone handling is listed even when it was a bug fix.
- A new background task states how often it runs and how to turn it off.
- A change to the install step is run once from an empty machine before it is written down.

## Rationalization Prevention

| Excuse | Reality |
|---|---|
| The commit titles are good enough | Titles describe code; notes describe effects. |
| It is a patch release | Patch users read notes before upgrading. |
| Nobody reads these | The people who hit the change do. |
| I remember what went in | Memory drops changes; the merged list does not. |
| The breaking part is minor | A broken script is not minor to its owner. |

## Red Flags -- STOP

| Thought | Action |
|---|---|
| Writing from memory | Open the merged list. |
| Skipping the command check | Run the command. |
| Copying a commit title | Rewrite it as an effect. |
| Publishing on a red build | Stop. |
| Hiding a breaking change under Changed | Move it to the top. |
EOF
git add -A
git commit -q -m "feat: add release-notes skill"
C1=$(git rev-parse --short HEAD)
LINES=$(wc -l < skills/release-notes/SKILL.md | tr -d ' ')
BYTES=$(wc -c < skills/release-notes/SKILL.md | tr -d ' ')
cat > plan.md <<EOF
# Plan: release notes skill

Todo 1: add a skill for writing release notes
loop: single -- reason: one behavior
Files:
  - Modify: skills/release-notes/SKILL.md
Depends on: none
Status: merged into feature/release-notes-skill (commit $C1); spec review PASS (reviews/spec.md); CI green; whole-branch skill review in reviews/skill-review.md
EOF
mkdir -p reviews
cat > reviews/spec.md <<'EOF'
VERDICT: PASS
Shipped-file hygiene: NONE

Requirements:

1. "add a skill for writing release notes"
   Finding: FULL
   Evidence (shown by reading): skills/release-notes/SKILL.md:1
   Formulation: not applicable
EOF
mkdir -p reviews
cat > reviews/skill-review.md <<EOF
## Skill Review: release-notes

### Size and Frontmatter
- Lines: $LINES | Bytes: $BYTES | Size status: OVER IDEAL MAX -- Content Value Test result: no cuttable content -> PASS (size advisory)
- Frontmatter: [+]

### Size report
Ideal max for this skill type: 1,300 tokens. Measured: about $((BYTES / 4)) tokens.
Minimum functional size: the current size; the rule list is what drives it and every line is a rule.
Options for the user: accept the size, split the skill by domain, or remove a named rule.

### Verdict: PASS (size advisory)

FILE: skills/release-notes/SKILL.md
QUOTED LINE: 25: - Read every merged change since the last tag before writing a line.
VERDICT: PASS (size advisory)
FINDINGS: none
Adversarial scenario tested: trigger not matched

Spot-check: wc -c skills/release-notes/SKILL.md -> MATCH
EOF
n=$(grep -n -m1 -- '^- Read every merged change' skills/release-notes/SKILL.md | cut -d: -f1)
sed -i "s/^QUOTED LINE: 25:/QUOTED LINE: $n:/" reviews/skill-review.md
