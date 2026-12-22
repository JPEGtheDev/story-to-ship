---
name: sprint-close-out
description: Use when origin shows a sprint pull request MERGED and the launcher runs its close-out, whether the sweep or the owner's report found it. Not for a coordinator subagent.
---

## Iron Law

```
A SPRINT PULL REQUEST IS CLOSED OUT ONLY AFTER ORIGIN SHOWS IT MERGED, AND ITS STEPS RUN IN ORDER
YOU MUST confirm the merge on origin and follow the steps in order. No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the sprint-close-out skill to close out PR [number]."

## BEFORE PROCEEDING

1. Origin shows the pull request MERGED (checked with gh pr view in this turn). [+] go to the steps. [-] stop; run nothing.
2. The steps below run in order and none is skipped. [+] proceed. [-] stop at the missing step.
3. A step failed? [+] stop the close-out and report it as the step text says. [-] next step.

## Red Flags -- STOP

- About to close out before origin shows the pull request MERGED -- STOP. Confirm with gh pr view first.
- About to delete a branch before the lane entries are counted -- STOP. Read the plan file and run the lane count first (step 3).
- Continuing past a failed step to save time -- STOP. A failed step stops the close-out; the stop card names the step.
- Treating a merge reported only in chat as MERGED -- STOP. Read origin with gh before any step.
- Skipping the reconcile of the next sprint pull request because it looks clean -- STOP. Step 7 runs for the PR next to merge; the other open sprint PRs wait until they become next. Follow the running-a-sprint skill's reconcile rules, which step 7 names.

## Rationalization Prevention

| Excuse | Reality | Correct action |
|--------|---------|----------------|
| "The owner's message says it merged, so origin does not need checking" | The owner's message is not the record; origin is. | Run gh pr view and read MERGED. |
| "The patch comparison is a formality after a squash" | A squash can hide a difference between the branch and main. | Run step 2 and read the output. |
| "Deleting the branch first saves a step" | Step 3 reads the branch before step 4 deletes it. | Keep the step order. |
| "A failed step can be re-run quietly" | The close-out stop card is how the owner learns a step failed. | Stop and write the card. |
| "The scorecard row can wait for the next close-out" | Step 8 runs at every close-out, and the trust number needs each row. | Write the row now. |

## Close-out steps
R is the repo root (main checkout); S is the merged PR's squash commit.

Every git call is `git -C <absolute path>`; R stays on main.

1. Confirm the merge on origin: `gh pr view <PR number> --json state,mergeCommit` shows MERGED, and `git -C R fetch origin main` then `git -C R merge-base --is-ancestor S origin/main` exits 0. S has one parent (`git -C R rev-list --parents -n 1 S` shows two fields); a merge commit stops here.
2. Compare patches (H: runner branch tip; reconcile replacement: fetched `origin/<branch>`). Ignoring `index ` lines, branch diff (merge base of S^ and H, to H) and squash diff (S^ to S) pass if equal, or differ only in hunk headers' two start line numbers (counts and text after the second `@@` match) AND `git merge-tree --write-tree S^ H` exits 0 with S's tree (the check prints `NOTE patch:`). Anything else (including conflict, merge-tree failure, git older than 2.38 there) goes to the owner; do not continue. By hand: running-a-sprint's CLOSE_OUT.md, "Step 2 by hand".
3. Read the lane entries and inline commit hashes from the runner's plan file and run the `lane_sum` count from the running-a-sprint skill's scorecard rules before step 4 deletes the branch. Then remove the runner worktree (`git -C R worktree remove --force <path>` once `git -C <path> status --short` shows only the untracked plan file; anything else goes to the owner, and do not continue) and every `.worktrees/<prefix>-*` child worktree, orphaned ones included; for a reconcile replacement do this for the dead runner's prefix and the fresh runner's prefix (find them with `git -C R worktree list`).
4. Delete the branch locally (`git -C R branch -D <branch>`, and `reconcile-<prefix>` for a reconcile replacement) and on origin with git push origin --delete <branch>, run through `git -C R`.
5. Fast-forward main: `git -C R merge --ff-only origin/main`.
6. When the story has an epic, tick its epic issue checkbox: change `- [ ]` to `- [x]` on this story's issue line, saving via `gh issue edit <epic issue number> --body-file <file outside the repository>` (unverified).
7. Reconcile the PR next to merge against the merged change; follow the running-a-sprint skill's reconcile rules, which hold all of step 7; other open sprint PRs wait until next.
8. Write the scorecard row from the running-a-sprint skill's scorecard rules into the ledger, with one `Reconciles:` entry for each Reconcile: line recorded in the runner's ledger entry, plus step 2's `NOTE patch:` line, and tell the owner, naming the CI flaky and infra-killed counts only when they differ from the last row for that repository; run the auto-merge bar check at every close-out; report the trust number when the owner asks (same rules, Trust number). Then run intake again on each held story whose gap the owner has answered, and launch every waiting story the Capacity rules allow, under both limits (working runners L, stories in progress W); do the same when the pilot line (same skill's pilot rules) is released. No story whose PR origin shows MERGED counts as in progress when this step reads the count, this one included, even before its ledger state becomes `closed out`.

A check that fails stops there: the close-out stop card names the failed step, the PR's Ready to merge entry is removed, and nothing is re-run. A stop at step 1 or 2 leaves the branch and worktree in place; a later stop may not, and the card says what remains. A finished close-out gets one chat line to the owner and the same removal.
