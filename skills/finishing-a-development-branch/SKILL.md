---
name: finishing-a-development-branch
license: MIT
description: Use when a development branch is complete and ready to merge.
---


## Iron Law

```
YOU MUST COMPLETE ALL FIVE STEPS BEFORE CONSIDERING A BRANCH CLOSED.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the finishing-a-development-branch skill to close out [branch name]."

---

## BEFORE PROCEEDING

Before beginning the branch ceremony:

1. All acceptance criteria from the original task are addressed (DONE or tracked in a new issue)
2. The host project's build command (as its docs define it) exits 0 - no build errors
3. The host project's test suite exits 0 - all tests pass
4. Every commit on the branch uses conventional commit format
5. No debug-only, Work In Progress (WIP), or dead code remains in the diff

[+] All met -> proceed through Steps 1-5
[-] Any unmet -> resolve the unmet item before starting the branch ceremony

---

## Step 1: Verification Gate

Before opening a PR or squashing commits, run the full verification sequence:

1. Run the host project's build command (as its docs define it) -- must succeed
2. Run the host project's test suite -- all tests green
3. Run the host project's formatter -- format clean
4. `git diff` -- verify no unintended changes from formatting

[+] All four pass -> proceed to Step 2
[-] Any fail -> fix before proceeding; do not open a PR against a red branch

See `verification-before-completion` skill for the complete gate.

---

## Step 2: Branch Audit

Before writing the PR, answer:

1. **Every acceptance criterion from the original task -- is it delivered?**
   List each criterion. Mark DONE or OPEN. Any OPEN item must be extracted to a new issue or be deliberately deferred (with the user's knowledge).

2. **Are there any open markers in the code?**
   Use the tool's open-marker scan (Step 4), or without the tool the open-marker scan in the fallback ([PRE_PR_SWEEP_FALLBACK.md](references/PRE_PR_SWEEP_FALLBACK.md)).
   Each hit must be either fixed now, converted to an issue, or accepted with a comment explaining why.

3. **Does the diff contain any accidental changes?**
   Run: `git diff main...HEAD`
   Review every file. Anything that doesn't belong on this branch must be reverted or moved to a separate branch.

4. **Is there dead code?**
   Unused functions, commented-out blocks, or prototype code left over from exploration must be removed.

5. **Has a pre-PR hygiene sweep been run over every changed tracked file?**
   Before opening or updating any PR, the tool run in Step 4 is that sweep. Without the tool, and for a dispatch prompt file (not on the branch diff), run the sweep in [PRE_PR_SWEEP_FALLBACK.md](references/PRE_PR_SWEEP_FALLBACK.md).
   Draft the PR body to a file, set `PR_BODY_FILE` to its path, and pass it with `gh pr create --draft --body-file "$PR_BODY_FILE"` (Step 4); the sweep covers it; `Closes #N` is expected.
   Also read every changed file for repo-internal jargon and unexpanded acronyms on first use, and a docs or README file for wording that picks out one specific test -- none has a reliable grep pattern.
   A real hit (any defect class the sweep names) is fixed before the PR goes up, no exceptions. Only a detector false positive or an item 2 accepted marker may be adjudicated in the PR body, named hit by hit; the fallback states the rule for bare doc-file names. A hit found after the PR is opened is a gate failure, not an adjudication candidate.

6. **Does any changed file ship to an execution context other than this authoring repo -- a plugin install, a package, a published doc?**
   If so, re-read that file from the consumer's seat before the PR opens: does every path, deictic phrase ("this repo", "here"), and invocation instruction still resolve where the reader actually sits? Cross-file consistency reviews do not check reader context -- this is a structural blind spot, so treat it as a standing audit dimension, not a per-incident fix.

7. **Does the drafted PR body state that the owner approved, confirmed, or chose anything?**
   List such sentences with the tool's PR-body review list, or the owner-claim grep in the fallback.
   Compare each listed sentence against the content of the owner message that did so (find it in this conversation, or in the session transcript file after a compaction; a bare "approve all" means the list it pointed at): every item the sentence says was approved appears in that message, word for word or in plain paraphrase. Text written after that message is labeled in the body as added after approval. If the message cannot be found, delete the sentence or ask the owner to confirm it. A claim of approval over text the owner has not seen is fixed before the PR goes up.

8. **Does the plan file promise an item for the PR body that the drafted body lacks?**
   List the promises with the tool's `--plan` check, or the plan-promise greps in the fallback.
   Then, for each listed line, take a distinctive phrase of the item it promises and count it in the body with `grep -cF -- "<phrase>" "$PR_BODY_FILE"`.
   A count of 0 means the promise is missing. Every promised item is found in the drafted body file before gh pr create runs; a missing one is added to the body, or the promise is struck from the plan and the owner is told why.

---

## Step 3: Commit Cleanup

Choose one of these four options -- do not mix them:

| Option | When to use |
|--------|-------------|
| **Squash into one commit** | Small feature/fix -- all changes tell one story |
| **Squash into logical groups** | Larger branch -- separate independent "feat", "test" (when already passing), and "refactor" commits; on a three-role branch (the `subagent-driven-development` skill's separate failing-test, passing-code, and refactor roles) with an intentional RED (failing-test) commit, keep each RED+GREEN (failing-test and passing-code) pair (including any fix-round RED+GREEN commits, plus stub/refactor commits as appropriate) in one passing commit rather than separating `test` (RED) from `feat`/`fix` (GREEN) |
| **Keep all commits** | Each commit is already clean, atomic, independently meaningful, and passes on its own -- do NOT keep raw intentional three-role RED commits when opening the PR |
| **Fixup rebase** | Clean commits with distinct subjects plus fixes that belong inside one of them -- record each fix with `git commit --fixup <sha>`, then, with a clean working tree, run `GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash "$(git merge-base main HEAD)"`; no editor opens; on any nonzero exit run `git rebase --abort`; after exit 0 confirm that `git diff ORIG_HEAD HEAD` prints nothing and that `git log --stat main..HEAD` shows each fix in its target commit; if either check fails, run `git reset --hard ORIG_HEAD`; for messy commits, shared subjects, a failed check, or an aborted rebase, take Squash into logical groups instead |

**Squash prescribed command:** Use `git reset --mixed HEAD~N`, not `--soft`: `--soft` carries staged hunks forward and can silently include unintended changes; `--mixed` clears the index so the new commit starts from a clean slate.

After reset:
1. Run `git status` -- confirm working tree is unchanged, index is empty.
2. Re-stage and commit with your squash message.
3. Run `git show --stat HEAD` -- verify the squash commit contains exactly the files you intended and nothing else.

**Three-role RED-commit squash:** After the `subagent-driven-development` skill's per-role boundary checks and Stage 1 (the `two-stage-review` skill's spec compliance review) role-commit reviews pass and before opening the PR on a three-role branch, capture `<pre-squash-tip>` with `git rev-parse HEAD` before running `git reset --mixed HEAD~N`, use **Squash into one commit** or **Squash into logical groups** (keeping each RED+GREEN pair -- including any fix-round RED+GREEN commits -- together so every resulting commit builds and passes tests on its own), verify `git diff <pre-squash-tip> HEAD` prints nothing (empty tree-equality diff), and re-run the test suite on each resulting commit (not only `HEAD` when creating multiple logical groups). PR creation stops until any non-empty tree-equality diff or failing post-squash test run is resolved.

**Every resulting commit must:**
- Build and pass tests on its own
- Use conventional commit format: `<type>[scope]: <description>`
- Have a body that answers "what changed and why" (not just "what")

See `versioning` skill for conventional commit rules.

---

## Step 4: PR Creation

**Title:** Must be a valid conventional commit message -- this becomes the squash commit on merge.
**Body:** Draft it to a file, set `PR_BODY_FILE` to its path, and create the PR with `gh pr create --draft --body-file "$PR_BODY_FILE"`.
**Draft:** Every pull request an agent opens is created as a draft (`--draft`) and stays a draft until CI is green and the whole-branch review has passed; the agent that owns the pull request then runs `gh pr ready <n>` (the whole-branch review is the agent's own Stage 2 pass over the branch diff and needs no ready pull request; a review requested from a person follows `gh pr ready`), and a pull request that is already ready returns to draft with `gh pr ready <n> --undo` when a later push changes it.
**Gate:** Run after the last commit, before `gh pr create --draft`, and before every push to an open PR; the tool reads committed text only. From the worktree root, when `test -f tools/pre_pr_check/pre-pr-check.sh` succeeds, run `sh tools/pre_pr_check/pre-pr-check.sh --base <base> --pr-body "$PR_BODY_FILE" --plan <plan file> --pr-title "<title>"` (omit `--plan` with no plan file; optional: `--strict`, `--taxonomy <file>`, `--json`) and paste its summary. Exit 2 (failed precondition) halts PR creation until fixed. Exit 1 (findings) halts it until each finding is fixed, or is a detector false positive or an accepted open marker (Step 2, items 2, 5) named hit by hit in the body. Fix campaign-tag warn lines too. Without the tool, use the fallback.
**Description must include:**
```
## What changed
[1-3 sentences: the change and its purpose]

## Why
[The problem this solves or the requirement it fulfills]

## Acceptance criteria
- [ ] [criterion 1]
- [ ] [criterion 2]

## Test plan
[How to verify this change works]

## Design decisions (if applicable)
[Paste the Design Decision Record from brainstorming, if one exists]
```

**Do NOT:**
- Open a PR against a failing CI
- Open a PR with "WIP" in the title unless explicitly flagging for early review
- Leave the PR description blank
- Include the per-session claude.ai/code link the harness footer adds -- omitting it is a standing override; end the body at the generic Claude Code attribution line (the commit-trailer Claude-Session line stays)
- Paste the harness's default footer unedited: its emoji prefix is non-ASCII. End the body with the plain line `Generated with [Claude Code](https://claude.com/claude-code)`.

---

## Step 5: After Merge

1. **Delete the branch** -- merged branches are dead weight
2. **Update linked issues** -- close any issues that were resolved
3. **Verify the merge commit built green** on main -- do not assume
4. **Remove any worktrees** created for this branch: `git worktree list` and prune

**Squash-merge note:** After a squash merge, `git branch --merged main` will NOT list the feature branch (the squash commit does not keep the branch tip as an ancestor), so do not read that as unmerged. Confirm by tree equality: `git diff <feature-branch> <squash-merge-commit>` returns empty when the content is on main. Then delete: `git branch -d <feature-branch>` works only while its local remote-tracking ref exists; once `git fetch --prune` removes that ref (stale after a host's auto-delete-on-merge), `-d` fails with "not fully merged", so use `git branch -D <feature-branch>` after tree equality has confirmed the content is on main.

---

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "I'll clean up the commits later" | Later never comes. Clean them now while context is fresh. |
| "The tests pass locally, CI will be fine" | Open the PR (Step 4), then wait for its CI run to finish green before asking for merge; local green is not CI green. |
| "It's close enough -- I'll fix it in follow-up" | Undefined follow-up is a polite word for "never." Open a tracking issue with a due date or do it now. |
| "The PR description can be filled in later" | PR descriptions written after the fact are summaries, not design records. Write them now. |
| "CI passed on the branch, merge is safe" | CI on the branch does not verify the merge commit. Verify CI is green on main AFTER the merge. |
| "The sweep hit is in a fixture or test input, so it doesn't count" | Fixture and test input files are tracked shipped files. A hit inside one is real -- fix it; adjudicate only a detector false positive or an accepted open marker. No fixture exemption. |
| "Reviewers will just read the diff -- the PR description is optional" | Reality: YOU MUST write the PR description before opening the PR. The diff shows what changed; the description explains why. |

---

## Red Flags -- STOP

- Opening a PR with failing tests -- **STOP.** Run the Step 1 Verification Gate; open the PR only when all four checks pass.
- Squashing commits without reading the resulting diff -- **STOP.** Run `git diff main...HEAD` (Step 2 Branch Audit, item 3) and read the squashed diff, then run `git show --stat <commit>` (Step 3 Commit Cleanup, item 3) for each commit the squash produced to confirm it lists exactly the files you intended.
- Merging without checking CI on main after merge -- **STOP.** Verify the merge commit built green on main (Step 5 After Merge, item 3).
- Closing a branch with OPEN acceptance criteria and no tracking issue -- **STOP.** Deliver each criterion or file a tracking issue (Step 2 Branch Audit, item 1).
- Pushing to open a PR without reading the full diff (`git diff main...HEAD`) line by line -- **STOP.** Run `git diff main...HEAD` and read every line (Step 2 Branch Audit, item 3) before pushing.
- "I'll skip the post-merge cleanup -- branches and worktrees can wait" -- **STOP. Delete the branch, close linked issues, and prune worktrees immediately after merging.**
- Opening a PR whose body says the owner approved text the owner has not seen -- **STOP. Match each approval claim to the owner message that made it (Step 2, item 7) and label text added after it.**
- Opening a PR with an item the plan promised for the body missing from it -- **STOP. List the promises and find each one in the drafted body file (Step 2, item 8) before gh pr create.**
- Opening a PR without `--draft` -- **STOP. Add `--draft` to `gh pr create` (Step 4); the agent marks it ready only after CI is green and the reviews have passed.**
