# Behavior Index -- Comparing Observed Behavior With Intended Behavior

The behavior-indexer agent is read-only. It lists every new or changed behavior in a git range as Given/When/Then lines with file:line, judges no intent and writes nothing. The coordinator (the parent) dispatches it and owns the comparison below. How the input reaches the agent (diff text in the prompt, or only the start and end commits) is stated by the coordinator's behavior-index step, not here.

## When the List Runs

- Once for the branch: after the last todo merges and CI is green, before the whole-branch Stage 2.
- Once more for each later change set that lands code on the branch: a Stage 2 fix, a red-CI own-code fix, a merge-conflict fix, a reconcile that resolved a conflict or ran a fix round (a clean rebase lands no code of this story and starts no list).
- No list result starts another list.
- A change set that only carries out the owner's keep or remove decisions (removing a behavior, adding the test for a kept one) starts no list.

## The Range

- Start: the end commit of the previous list, read from the latest `list <start>..<end>` line under `## Behavior decisions`. For the first list, the branch's merge base with origin/main.
- End: the branch head.
- After a rebase, or after a stale base merge since the previous list (the old end commit may not be an ancestor of the head, and a merge brings in other work from origin/main), use the merge base with origin/main as the start and the head as the end, and compare with the decisions ledger so lines already ruled on are not raised again.

## The Comparison

Read the list and compare each line with intended behavior:

- the story's acceptance criteria, the plan, and the owner's answers on the issue;
- the decisions ledger (the `## Behavior decisions` section of the plan file, or of the pull request body when there is no plan file).

Classify each line:

| The line | Result |
|----------|--------|
| Matches an acceptance criterion or the plan | Intended. Not raised. |
| Matches a recorded decision | Decided. Not raised again. |
| Matches neither | Unintended and undecided. Raise it. |

The parent never adds a test, scenario, criterion or code of its own for a listed behavior. Only the owner's choice (below) leads to either.

## Raising

Send one owner question hand-back for the story. It holds one keep or remove line per unintended behavior: the Given/When/Then line and its file:line, with the parent's recommendation for each.

There is no hand-back outside a story run: the parent ends its turn with a prompt to the owner that holds the same keep or remove lines, and resumes when the owner answers.

The run stops there. Stage 2 and the hand-back of a ready pull request wait, and the run resumes when the owner answers.

## The Owner's Choice

- Keep: the behavior gets a test in the same story. When the changed code had no test, write a characterization test from the code's observed output (the `testing` skill's rule for a test pinning existing behavior).
- Remove: the behavior is taken out of the change.
- There is no keep without a test.

Record each decision in the plan file under the heading `## Behavior decisions`, one line each: `keep:` or `remove:` followed by the Given/When/Then line and the file:line. Record each list's range there too, as a line `list <start>..<end>`, besides the `keep:` and `remove:` lines. With no plan file, the lines go in the pull request body under the same heading.

## When the Agent Cannot Deliver

- BLOCKED (an unresolvable range): stop the step and raise the blocked range to the owner. Never invent a list.
- A list over the 4,000-character cap goes to a /tmp file named on a `Detail:` line: read that file in full before comparing.
