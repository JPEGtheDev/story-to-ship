# Subagent-Driven Development (SDD) Rationale -- Why, Evidence Mandate, Delegation, Anti-Patterns

## Why Subagents Are Mandatory

Using subagents is discipline, not convenience:

- **Main context fills fast.** Once full, early instructions -- including iron laws -- are evicted. Keep context lean.
- **Subagents search without your bias.** They confirm or deny theories precisely because they lack your assumptions.
- **Parallel dispatch is faster.** Five explore agents simultaneously beat five sequential searches.
- **Subagents keep your diff clean.** Exploratory dead-ends and interim summaries never pollute main context.

## Empirical Evidence Mandate

**No theory, assumption, or belief is acceptable as a basis for action. Every claim must be backed by empirical evidence.**

**Acceptable evidence:**
- Code you read yourself -- opened the file, saw the line
- Test output you ran yourself -- executed the command, read the result
- Documentation cross-checked against actual source code
- A/B test results -- implemented both, compared outcomes
- A targeted test written to prove or disprove the theory

**Not acceptable:**
- Memory ("I remember this worked")
- Confidence ("I'm sure the parser handles this")
- Assumption ("It should work because Y")
- Prior success ("It worked last time")

If you cannot point to a specific file, line, or test run -- dispatch a subagent.

## Red Flags -- STOP

See the canonical Red Flags table in `../SKILL.md`.

## Delegation Quality Rules

- **One clear objective per subagent** -- no multi-part briefs
- **Assign Problems Not Tasks:** delegate the outcome, not the steps -- see the `writing-plans` skill -- 'Assign Problems Not Tasks' principle.
- **State the return format explicitly** -- tell it exactly what to give back
- **Provide complete context** -- subagents are stateless
- **Fresh context per task** -- never share session history; it contaminates the subagent's search
- **Accept findings unless they conflict with evidence you verified yourself**
- **If a subagent finds something unexpected: treat it as a hypothesis; verify before acting**

## Anti-Patterns

| Anti-pattern | Why it fails |
|---|---|
| "I'll check this myself" (for 5+ files) | Fills context, biased by assumptions |
| Skipping Stage 1 review because "it looks right" | Spec gaps ship; quality review doesn't catch them |
| One agent reviewing more than two files, or two unrelated ones | Coverage is shallow; the cap is two files that implement one change, each with its own verdict block |
| Acting on subagent findings without verifying | Subagents can be wrong -- findings are hypotheses |
| Dispatching without a clear return format | Agent returns noise |
| Sharing full session history as context | Contaminates search; subagent inherits your assumptions |
| Reporting DONE before 2-stage review | Code exists; correctness unverified |

## Canary Rationale

This is the observable signal that step 3 of BEFORE PROCEEDING was executed, not skipped. A less powerful model can produce it mechanically: run step 3, paste the output.

**Note:** The canary raises the cost of skipping for compliant agents -- it is not cryptographically bound to execution.

## Dispatch Decision Table Context and Forces

**Context:** Deciding, for one step of a todo, whether to dispatch an agent or do the step inline in the coordinator's own context.
**Forces:** Inline is cheaper and faster and needs no worktree, but it inherits the coordinator's assumptions and reads files into a context that is already large. A dispatch pays a fixed prefix (the agent's skills and template) and a worktree, but returns an independent result. The table draws the line at read-only work that is small enough to fit, plus one write-side lane the guard hook enforces: a literal prose edit under the caps; anything else that writes a file, or reads more than a couple of files, is dispatched.

## Rationalization Rows Moved Out of SKILL.md by an Owner Exception

The two rows below belong to the Rationalization Prevention table of `../SKILL.md`. They moved here by an owner exception to keep SKILL.md under its byte limit; the rule of each stays enforced in the Red Flags table of `../SKILL.md`.

| Excuse | Reality |
|--------|---------|
| "These todos form a natural 'Phase N' -- I'll dispatch them together" | Phase is a planning label, not a dispatch unit. Compound dispatch bypasses the sizing gate -- the outlier agent cost is proportional to the bundled scope. Split unconditionally. One todo = at most one implementer dispatch (a `loop: three-role` todo uses role dispatches: an optional stub, then test-writer, pass-maker and refactorer); never bundle two todos into one dispatch. |
| "The check is a one-line grep -- it obviously fires on the target" | Every externally caught defect (found by the user or a subagent, not by the coordinator) in one scored coordination session (a session the postmortem reviewer scored with its Correction-source audit row) was a one-line check that could not fire as claimed: a fixed-string grep on a phrase that wraps, a filter that breaks on an indented continuation, a line offset that assumed a fixed header. Each cost a full implementer or reviewer round. Run the check on a must-pass and a must-fail input before dispatch and paste both. |

## Inline Lane Guard Hook Parenthetical

Text removed from the Inline lane row of the Dispatch Decision Table in `../SKILL.md`: (the inline-edit guard hook counts each edit this way, sums the file's edits over the session, and denies past either cap or on any other file type)

## Related Skills

- `two-stage-review` -- handles every implementer result: status code, canary confirmation, Stage 1 spec review, Stage 2 quality review
- `using-git-worktrees` -- isolation for every dispatched agent
- `dispatching-parallel-agents` -- parallel dispatch patterns; one worktree per agent
