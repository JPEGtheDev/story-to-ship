# Pre-PR Sweep Fallback

Manual version of the pre-PR gate. Use it when the repository has no `tools/pre_pr_check/pre-pr-check.sh`, and for a dispatch prompt file, which is not on the branch diff and which the tool cannot scan. Where the tool exists, the gate in Step 4 of the skill replaces the branch sweeps below.

## Sweep over every changed file

Before opening or updating any PR, from the worktree root, run a repo-wide sweep over every file changed on the branch:
```
for f in $(git diff --name-only main...HEAD); do
  [ -f "$f" ] || continue
  grep -nE '[A-Z][0-9]{1,2}' "$f"      # campaign/planning labels (letter+digit tags, e.g. FS3, T11c, A14, R2, Q2)
  grep -nE '#[0-9]+' "$f"              # issue-number tags
  grep -nE '\b[Ii]ssues?[ ]+#?[0-9]+\b' "$f"   # spelled-out issue references (the word issue, then a number)
  grep -nP '[^\x00-\x7F]' "$f"         # non-ASCII characters
  grep -nE '(\.\./\.\./skills/|skills/[A-Za-z0-9_-]+/references/)' "$f"   # cross-tree file references in non-machine contexts
  grep -nE '\b[A-Z][A-Z0-9_]{2,}\.md\b' "$f"   # bare doc-file names -- real only when the scanning file is a skill or agent-template file AND the named file lives in a different skill tree
done

for f in $(git diff --name-only main...HEAD -- 'docs/*' '*README.md'); do
  [ -f "$f" ] || continue
  grep -nE '[A-Za-z0-9_.]+Tests?\b' "$f"      # test identifiers named in documentation -- docs/README only: source has real *Tests identifiers; unscoped run floods on matches
done
```
Draft the PR body to a file, set `PR_BODY_FILE` to its path, and pass it with `gh pr create --draft --body-file "$PR_BODY_FILE"` (Step 4). Run the non-ASCII grep over that file as well; issue references in the body (`Closes #N`) are expected there and the other patterns do not apply to it:
```
grep -nP '[^\x00-\x7F]' "$PR_BODY_FILE"   # the drafted PR body: non-ASCII only
```
Also read every changed file for repo-internal jargon a reader with no project context could not resolve from the file alone, and for unexpanded acronyms on first use -- neither has a reliable grep pattern. For a file under docs/ or named README, also read for wording that picks out one specific test without naming an identifier a grep could catch -- for example a phrase like "the layering test asserts ...".
A real hit -- a campaign or planning label, an issue-number tag or a spelled-out issue reference, repo-internal jargon, an unexpanded acronym, a cross-tree file reference (a slash path, or a bare doc-file name cited by a skill or agent-template file, naming a file in a different skill tree), a test identifier named in a documentation file, or a non-ASCII character -- is fixed before the PR goes up, no exceptions. Only a detector false positive -- a regex match that is not actually one of the defect classes above -- may instead be adjudicated in the PR body, named hit-by-hit. Bare doc-file name matches are the sole class exempt from hit-by-hit naming: adjudicate them as one class, stating the hit count and that either every hit names a file outside any other skill tree, or the citing file is outside skills/ and agents/, where the `writing-skills` skill's Cross-Skill Reference Rule does not bind. A hit found later -- after the PR is opened -- is a gate failure, not an adjudication candidate.

## Open-marker scan

Scan the branch diff for the open-marker words in the command below:

Run: `root=$(git rev-parse --show-toplevel) && git -C "$root" diff --name-only -z --diff-filter=d main...HEAD | xargs -0 -r git -C "$root" --literal-pathspecs grep -InE "TODO|FIXME|HACK|XXX" --`
Judge the scan by what it prints, not by its exit status: no output at all means clean; a `fatal:` or `error:` line means the scan did not run, so fix the cause and re-run.

## Owner-claim list for the PR body

List the PR body sentences that say the owner approved, confirmed, or chose something:

`grep -nEi '(owner|user)[^.]{0,60}(approved|confirmed|chose|picked|signed off|ruled)|(approved|confirmed|chosen|signed off) by the (owner|user)' "$PR_BODY_FILE"`

## Plan-promise check

List what the plan file promises for the PR body, run from the worktree root, then count each promised item in the body:

`grep -nEi 'PR[ -]body|pull request body|PR description' plan.md`
`grep -cF -- "<phrase>" "$PR_BODY_FILE"`

## Dispatch-prompt sweep

Write the prompt to a file, set `PROMPT_FILE` to its path, and run the changed-file sweep above over it, with `$PROMPT_FILE` in place of `$f`. Paste the sweep output, or write `0 hits`, in the dispatch turn.

## Fixture and test input files

A sweep hit inside a fixture or test input file still counts. Fixture and test input files are tracked shipped files like any other file on the branch. A label or jargon hit inside a fixture is a real hit -- fix it, no exceptions; the PR body may adjudicate a sweep match only when it is a detector false positive, not actually one of the defect classes. No exemption for fixture or test-input scenarios.
