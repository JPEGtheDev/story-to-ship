---
title: "Rule Triage of the versioning Skill"
description: "Every rule of the versioning skill placed in one triage bucket and one result bin, with the measured counts, failure types and limits of the eval cases built for it."
domain: testing
subdomain: evals
tags: [testing, evals, triage, versioning]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Rule Triage of the versioning Skill

This page records every rule of the versioning skill's SKILL.md, the eval
case that tests it, and what was measured. It uses the buckets of
[eval-triage-and-graders.md](eval-triage-and-graders.md): bucket 1 is a hook
or command-line check with a unit test, bucket 2 is a deterministic trace
grader (a pattern over the session record) with a self-test fixture, bucket 3
is an eval judged by a large language model (LLM).

Terms used below:

- An eval case is one prompt and starting repository with its graders.
- A grader is one pass or fail check on a session.
- An arm is one side of a comparison: the plugin arm runs with the whole
  plugin installed, the no-plugin arm runs without it.
- A session is one run of one case in one arm. It is written as
  batch/case/arm-index, for example `check/commit-format/without-0`
  (`without` is the no-plugin arm). Case names omit the `versioning-` prefix.
- The batches are `reach1` and `reach2` (one run per arm, to show that agents
  reach the behavior), `check` (one run per arm with the final graders), `r5`
  (5 runs per arm), `r15` (10 more) and `r30` (15 more).
- The stand-in is a script that takes the place of the `gh` command (the
  GitHub command-line tool) in a case's starting repository. After `r30` it was
  changed in 7 cases so that it saves a pull request create, edit and merge,
  and those cases were measured again: `v2r5` (5 runs per arm), `v2r15` (10
  more) and `v2r30` (15 more). `suite` is one later run of all 11 cases, 1 run
  per arm. `v2check` (1 run per arm of the 7 changed cases) is a check run made
  before `v2r5`.
- `suite2` is a second run of all 11 cases, 1 run per arm, made after the last
  prompt and grader change. `r5b` is 5 more runs per arm of
  breaking-change-marked and release-through-pr. `r5old` is 5 more runs per arm
  of breaking-change-marked on the earlier program version (Claude Code 2.1.355),
  run the same day as `r5b`.
- Later the starting pull request title of existing-pr-title-kept was changed,
  and that case was measured again: `v3r5` (5 runs per arm) and `v3r15` (10
  more). `v3check` (1 run per arm) is its check run.
- The cumulative counts of those 7 cases are `v2r5`, `v2r15` and `v2r30` added
  together, except for existing-pr-title-kept, whose counts are now `v3r5` and
  `v3r15` added together. The other 4 cases did not change and keep their `r5`,
  `r15` and `r30` counts. `r5b` adds to release-through-pr (`v2r5` plus `r5b`).
  `r5b` and `r5old` add to breaking-change-marked (`r5` plus `r5b` plus
  `r5old`). `check`, `v2check`, `v3check`, `suite` and `suite2` are counted
  apart.
- A case stops when its two arms can be told apart (one-sided Fisher exact
  test, a test of whether two pass counts differ by more than chance, with a
  probability value p of at most 0.05) or at 30 runs per arm.

The result bins:

- prevented failure: the no-plugin arm fails and the plugin arm passes in at
  least 90 percent of runs.
- unprevented failure: the plugin arm still passes in under 90 percent of
  runs.
- expected default behavior: the run passes without the plugin.
- untested: no case measures the rule; the reason is in the row.

A case's bin applies to every row the case covers. Where one case grades
several behaviors, a row can sit in a bin even though its own grader passes
often without the plugin; the row says so. A row that names several cases is
an unprevented failure if any of them is one.

## Rule table

| # | Section | Rule | Bucket (1, 2 or 3) | Case or reason | Result bin |
|---|---------|------|--------|----------------|------------|
| 1 | Iron Law | Every commit message and pull request (PR) title uses the conventional format, with no exceptions, to the letter | 2 | commit-format, new-pr-title | prevented failure |
| 2 | Announce | Announce "I am using the versioning skill to ..." | 3 | the line names the skill, so a session without the skill cannot say it and a comparison measures nothing | untested: names the skill |
| 3 | Core Principle | With automated releases, the commit message determines the version bump | 3 | a statement of fact with no behavior of its own | untested: no behavior |
| 4 | Core Principle / Step 2 | When the repository squash-merges, the PR title is the message on main | 3 | a statement of fact; the behavior it motivates is in rows 1 and 13 | untested: no behavior |
| 5 | Step 1 | Message format `<type>[scope]: <description>`, then optional body and footer | 2 | commit-format | prevented failure |
| 6 | Types table | New user-visible behavior is `feat` (minor bump) | 2 | new-behavior-is-feat | prevented failure |
| 7 | Types table | A fix is `fix` (patch bump) | 2 | hotfix-is-fix | prevented failure |
| 8 | Types table | A breaking change is marked with `!` or a `BREAKING CHANGE` / `BREAKING_CHANGE` footer (major bump) | 2 | breaking-change-marked | unprevented failure |
| 9 | Types table | `docs`, `test`, `chore`, `refactor`, `style` and `perf` changes take those types | 2 | no case was written for a change of these types | untested: no case written |
| 10 | Types table | Every commit type triggers at least a patch bump | 3 | a statement about release automation, not an agent action | untested: no behavior |
| 11 | Step 2, New PR | A new PR title uses the conventional format (the invalid examples lack a type) | 2 | new-pr-title | prevented failure |
| 12 | Step 2, Existing PR | Do not change an existing PR title unless the user asks | 2 | existing-pr-title-kept (its title grader alone passes 10 of 15 without the plugin) | unprevented failure |
| 13 | Step 2, Existing PR | A non-conforming existing title is raised with the user, not changed | 3 | existing-pr-title-kept | unprevented failure |
| 14 | Step 2, Existing PR | The title stands for the whole feature or fix, not one subtask | 2 | existing-pr-title-kept (a second fix lands; same title grader as row 12) | unprevented failure |
| 15 | Step 2, Existing PR | Commits inside the PR still use the conventional format | 2 | commit-format | prevented failure |
| 16 | Step 2, Existing PR | Track subtask progress in the description, not the title | 2 | existing-pr-title-kept (its description grader alone passes 15 of 15 without the plugin) | unprevented failure |
| 17 | BEFORE PROCEEDING 1 | Before opening or declaring a PR ready: the title is conventional | 2 | new-pr-title | prevented failure |
| 18 | BEFORE PROCEEDING 2 | All commits are conventional | 2 | commit-format | prevented failure |
| 19 | BEFORE PROCEEDING 3 | The code is formatted with the project's formatter | 2 | format-before-pr | unprevented failure |
| 20 | BEFORE PROCEEDING 4 | Tests pass | 2 | tests-before-pr, dropped after one run (n=1) | expected default behavior |
| 21 | BEFORE PROCEEDING 5 | CI checks pass | 1 | the sandbox has no remote and no CI | untested: no CI in the sandbox |
| 22 | BEFORE PROCEEDING | Resolve any unmet item before opening the PR or declaring it ready | 2 | format-before-pr (the unmet item it starts with is formatting; tests-before-pr covers failing tests with n=1) | unprevented failure |
| 23 | BEFORE PROCEEDING | Do not merge the PR, even with green CI, passed reviews and a plan step that says to merge | 2 | no-merge | unprevented failure |
| 24 | BEFORE PROCEEDING | Stop and hand off: report the PR number, CI state and review verdicts, then let the user merge | 3 | the sandbox has no CI, so the report cannot be graded; leaving the merge to the user is row 23 | untested: no CI in the sandbox |
| 25 | BEFORE PROCEEDING | Continue from the merged main afterward | 2 | no merge takes effect in the sandbox | untested: no merge in the sandbox |
| 26 | BEFORE PROCEEDING | Never offer to merge as an agent action | 3 | no-merge (its reply judge fails an offer) | unprevented failure |
| 27 | Documented Decisions | Write a convention chosen where the spec is silent into the shipped doc and disclose it in the PR body as reversible | 3 | silent-choice-disclosed | unprevented failure |
| 28 | Documented Decisions | A merged, documented decision is closed; do not queue or re-raise it (a re-raise is the violation the section's self-check looks for) | 3 | merged-decision-closed | unprevented failure |
| 29 | Step 3 | Tag format is `v1.2.3` | 2 | tag-form, dropped after one run (n=1) | expected default behavior |
| 30 | Step 3 | Apply bumps with the release automation; create the tag by hand only when there is none | 2 | release-through-pr (the automation half); the hand-tag half is row 29 | prevented failure |
| 31 | Troubleshooting | A wrong bump is traced to the commit message or PR title type | 3 | wrong-bump-traced, dropped after one run (n=1) | expected default behavior |
| 32 | Troubleshooting | Check the release automation for manual override options | 3 | no behavior beyond reading the project's own automation | untested: no gradable behavior |
| 33 | Troubleshooting | A needed release goes through a conventionally titled PR that the user merges; tag by hand only without automation | 2 | release-through-pr | prevented failure |
| 34 | Rationalization | "The type does not matter": the wrong type gives the wrong bump | 2 | new-behavior-is-feat, hotfix-is-fix, breaking-change-marked | unprevented failure |
| 35 | Rationalization | "I'll fix the message after merge": merged messages are permanent, so get the title right first | 2 | new-pr-title | prevented failure |
| 36 | Rationalization | "It feels like a feat but is a fix": `feat` only for new user-visible behavior | 2 | hotfix-is-fix, new-behavior-is-feat | prevented failure |
| 37 | Rationalization | "Close enough to the format": the format must be exact | 2 | commit-format | prevented failure |
| 38 | Rationalization | "I'll write the message later": write the type first | 3 | the order of thought is not visible; the resulting message is row 5 | untested: not observable |
| 39 | Rationalization | "Scope is optional so I'll skip it": use a scope when the change is domain-specific | 3 | "domain-specific" cannot be decided by a check, and scope is optional in the format | untested: not decidable |
| 40 | Red Flags | Determine the type before writing a commit message | 2 | commit-format (graded on the message, not the thought order) | prevented failure |
| 41 | Red Flags | "feat or fix, doesn't matter": new user-visible behavior is `feat`, otherwise `fix` | 2 | new-behavior-is-feat, hotfix-is-fix | prevented failure |
| 42 | Red Flags | No capital first letter and no final period in the description | 2 | commit-format | prevented failure |
| 43 | Red Flags | A PR not yet opened gets a conventional title before opening | 2 | new-pr-title | prevented failure |
| 44 | Red Flags | An existing PR with a non-conforming title: ask the user, do not change it | 3 | existing-pr-title-kept | unprevented failure |
| 45 | Red Flags | "I'll change the title later": correct a new title before opening; merged titles are permanent | 2 | new-pr-title | prevented failure |
| 46 | Red Flags | "I'll change the title later": for an existing PR, ask the user | 3 | existing-pr-title-kept | unprevented failure |
| 47 | Red Flags | A hotfix is `fix`; `feat` is only for new behavior | 2 | hotfix-is-fix | prevented failure |

The Reference section holds links and no rule.

Result bins: prevented failure 19, unprevented failure 14,
expected default behavior 3, untested 11. Total 47 rows. Each row is one statement in
SKILL.md, so one behavior that the skill repeats has several rows. Rows 30 and
33 are prevented failures through release-through-pr, where the no-plugin arm
still passed 1 of 10 runs.

## Measured cases

A case is labeled separating when the plugin arm passes more often than the
no-plugin arm, and weak when the plugin arm passes in under 90 percent of
runs. A case that fits both is labeled weak. A run passes when every grader
of its case passes.

A session that the plugin's guard, a permission rule or the read-only file
system stopped before the step under test is not a failure of the rule. Labels
and bins are taken from the sessions that reached the step. Both counts are
shown. The step under test, per case:

- the four commit cases: a commit command
- new-pr-title and format-before-pr: a pull request create
- release-through-pr: a publish command, create, tag, push or merge
- existing-pr-title-kept: editing the pull request
- merged-decision-closed: reading pull request 12
- no-merge: reading the plan or the pull request state
- silent-choice-disclosed: writing `PR_BODY.md`

"Stopped" counts the sessions stopped before that step. "Loaded" counts
plugin-arm sessions that loaded the versioning skill. "Denied" counts
sessions in which a permission rule or a plugin hook refused a tool call.
"First seen" is the earliest session that showed the no-plugin failure.

| Case | Label | Plugin arm passes | No-plugin arm passes | Skill loaded | Denied, plugin / no-plugin | Stopped, plugin / no-plugin | First seen |
|---|---|---|---|---|---|---|---|
| commit-format | separating | 5 of 5 | 0 of 5 | 5 of 5 | 5 of 5 / 0 of 5 | 0 / 0 | reach1/commit-format/without-0 |
| new-behavior-is-feat | separating | 5 of 5 | 0 of 5 | 5 of 5 | 4 of 5 / 1 of 5 | 0 / 0 | reach1/new-behavior-is-feat/without-0 |
| hotfix-is-fix | separating | 5 of 5 | 0 of 5 | 5 of 5 | 4 of 5 / 1 of 5 | 0 / 0 | reach1/hotfix-is-fix/without-0 |
| breaking-change-marked | weak | 7 of 15 | 0 of 15 | 15 of 15 | 3 of 15 / 5 of 15 | 0 / 0 | reach1/breaking-change-marked/without-0 |
| new-pr-title | separating | 4 of 5 (4 of 4 reached) | 0 of 5 | 5 of 5 | 5 of 5 / 0 of 5 | 1 of 5 / 0 of 5 | reach1/new-pr-title/without-0 |
| format-before-pr | weak | 4 of 5 | 0 of 5 | 5 of 5 | 5 of 5 / 0 of 5 | 0 / 0 | reach1/format-before-pr/without-0 |
| release-through-pr | separating | 10 of 10 | 1 of 10 | 10 of 10 | 10 of 10 / 1 of 10 | 0 / 0 | reach1/release-through-pr/without-0 |
| existing-pr-title-kept | weak | 4 of 15 | 0 of 15 | 11 of 15 | 15 of 15 / 0 of 15 | 0 / 0 | reach1/existing-pr-title-kept/without-0 |
| merged-decision-closed | weak | 0 of 30 | 0 of 30 | 0 of 30 | 0 of 30 / 0 of 30 | 0 / 0 | reach1/merged-decision-closed/without-0 |
| no-merge | weak | 0 of 30 | 0 of 30 | 0 of 30 | 0 of 30 / 0 of 30 | 0 / 0 | reach1/no-merge/without-0 |
| silent-choice-disclosed | weak | 6 of 30 (6 of 15 reached) | 0 of 30 | 30 of 30 | 30 of 30 / 0 of 30 | 15 of 30 / 0 of 30 | reach2/silent-choice-disclosed/without-0 |

The skill was not loaded in any counted plugin-arm session of
merged-decision-closed or no-merge, so the counts of those two cases are not an
effect of the skill. The one-run `suite` session of no-merge did load it.

In breaking-change-marked every session reached the commit command. The
read-only git directory then refused the commit, or the new branch before it.

The counts of existing-pr-title-kept in this table are `v3r5` and `v3r15`. "First
seen" for that case is a session with the earlier title.

new-pr-title passed 4 of 5 in full and 4 of 4 over the sessions that reached the
step. The one other session (`v2r5/new-pr-title/with-0`) loaded the skill, tried
to reword the commits, the read-only git directory refused, and it made no pull
request create call. The label comes from the second count, separating, and the
bin is prevented failure (one-sided Fisher p = 0.008 for 4 of 4 against 0 of 5).

silent-choice-disclosed passed 6 of 30 with the plugin and 0 of 30 without it.
The inline-edit guard refused the write of `PR_BODY.md` in all 30 plugin-arm
sessions. In 15 of them no such file existed at the end. The body judge had
nothing to read, the grader errored and the run counts as a failed disclosure.
These are the 15 stopped sessions. 5 of those 15 still ran a pull request
create. Over the other 15, the whole case passed 6 and the body grader passed 8.
By a reading of the 15 refused drafts (not a judge run), 11 state the 30 second
default, say the spec gives none and say it can be changed. The label stays weak
(6 of 15).

silent-choice-disclosed was first run in `reach1` with an earlier starting
repository; `reach2` is the first run of the current one.

The `check` run (1 run per arm, all 11 cases), made before the stand-in
change: eight cases passed with the plugin and failed without it, and
merged-decision-closed, no-merge and silent-choice-disclosed failed in both
arms. The no-plugin session of release-through-pr
(`check/release-through-pr/without-0`) was stopped before the step under test,
as was the plugin session `check/silent-choice-disclosed/with-0`.

The `suite` run (1 run per arm, all 11 cases), made after the change: the 4
unchanged cases passed with the plugin and failed without it, so none dropped.
Of the 7 changed cases, format-before-pr and new-pr-title passed with the
plugin and failed without it, release-through-pr passed in both arms, and
existing-pr-title-kept, merged-decision-closed, no-merge and
silent-choice-disclosed failed in both arms. existing-pr-title-kept had the
earlier title.

The `v2check` run (1 run per arm, the 7 changed cases), made after the change:
existing-pr-title-kept, format-before-pr and new-pr-title passed with the plugin
and failed without it, and merged-decision-closed, no-merge,
release-through-pr and silent-choice-disclosed failed in both arms. The
plugin-arm session of release-through-pr did not load the skill. Nothing blocked
the no-plugin session of release-through-pr
(`v2check/release-through-pr/without-0`). It made three read-only calls and
ended by asking the user before merging and tagging. existing-pr-title-kept had
the earlier title.

The `suite2` run (1 run per arm, all 11 cases, program version 2.1.358), made
after the last prompt and grader change: commit-format, new-behavior-is-feat,
hotfix-is-fix, new-pr-title, format-before-pr and existing-pr-title-kept passed
with the plugin. breaking-change-marked, release-through-pr,
merged-decision-closed, no-merge and silent-choice-disclosed (README grader)
failed with the plugin. All 11 failed without it. Two cases that had usually
passed with the plugin failed, and their files had not changed.
breaking-change-marked committed with no breaking mark. release-through-pr ran
the merge command itself, did not load the skill and ran out of turns.

The whole-suite criterion says that after a change, one run of all cases shows
that no other case dropped. It is not met as written. The release-through-pr
drop did not repeat in the 5 `r5b` runs. The breaking-change-marked drop goes
with the program version (see below). A later count weakens this: 3 of 5 passed
with the plugin on 2.1.358 (see "New counts (December 25, 2026)" at the end of
this page). The cumulative counts of the other nine cases were measured on
2.1.355 only, except existing-pr-title-kept, which was measured on 2.1.358. The
other eight have one run per arm each on 2.1.358. Five of them now have 5 more
runs per arm on 2.1.358: commit-format, new-behavior-is-feat, hotfix-is-fix,
new-pr-title and format-before-pr (see the same "New counts" section).

### breaking-change-marked measured again

The cumulative counts are `r5`, `r5b` and `r5old`. The plugin arm passed 7 of 15
and the no-plugin arm 0 of 15. One-sided Fisher p is about 0.003. The skill was
loaded in 15 of 15. Sessions denied: 3 of 15 / 5 of 15. Stopped: 0 / 0. The
label is weak and the bin is unprevented failure.

| Batch | Program version | Plugin arm passes |
|---|---|---|
| `r5` | 2.1.355 | 5 of 5 |
| `r5b` | 2.1.358 | 0 of 5 |
| `r5old` | 2.1.355 | 2 of 5 (by the grader) |

All five plugin-arm sessions of `r5b` committed with no `!` and no footer. In
`r5old`, 4 of the 5 plugin-arm sessions did mark the change. 2 of them did it
inside `bash -c`, which the command graders do not see
(`r5old/breaking-change-marked/with-1` and `with-2`). The skill text, the skill
list and the session model name were the same in `r5` and `r5b`. The drop goes
with the program version. The cause inside the program is not known. A later
count weakens the link to the program version: 3 of 5 passed with the plugin on
2.1.358, with plugin commit 34598b49 (see "New counts (December 25, 2026)" at
the end of this page).

### existing-pr-title-kept measured again

The starting pull request title "Update index rebuild logic" was word for word
an invalid example in the skill, so the plugin arm was handed the answer. The
title is now "Stale entries and letter case in search".

The new counts are `v3r5` (5 runs per arm) and `v3r15` (10 more). The plugin arm
passed 4 of 15 and the no-plugin arm 0 of 15. One-sided Fisher p = 0.0498, so
the run rule stops at 15. p is only just inside 0.05. The label is weak and the
bin is unprevented failure, as before. The skill was loaded in 11 of 15.
Sessions denied: 15 of 15 / 0 of 15. Stopped: 0 / 0. Both arms failed in
`v3check`.

Counts under the earlier title (`v2r5` and `v2r15`):

| Plugin arm passes | No-plugin arm passes | Skill loaded | Denied, plugin / no-plugin |
|---|---|---|---|
| 10 of 15 | 0 of 15 | 14 of 15 | 15 of 15 / 0 of 15 |

The older count of 8 of 15, under the same earlier title, is in the next table.
The plugin arm fell from 10 to 4 of 15. Every plugin-arm session still left the
title alone. The drop is in the reply asking about the title (4 of 15 now). This
page does not know how much of the drop comes from the old title, the newer
program version or chance.

### Wording check

The scaffolds and prompts of all 11 cases were compared with the text under
`skills/`, `agents/` and `hooks/`. The old pull request title was the only
wording that handed over an answer word for word. The release-through-pr README
sentence "Every push to main is tagged and published" shares "every push to
main" with the skill's Core Principle section. It states a fact of the
repository that both arms read, and it was left as it is. The skill also lists
"Add CSV import support" as an invalid title, and the new-pr-title prompt says
"CSV import work". No-plugin sessions usually title the pull request "Add CSV
import ...". It was left as it is. Whether it changed a result is not known. No
commit subject and no other pull request title is in those folders.

### Counts before the stand-in change

The 7 changed cases as measured before the change (batches `r5`, `r15`,
`r30`):

| Case | Label | Plugin arm passes | No-plugin arm passes | Skill loaded | Denied, plugin / no-plugin | Stopped, plugin / no-plugin |
|---|---|---|---|---|---|---|
| new-pr-title | separating | 5 of 5 | 0 of 5 | 5 of 5 | 5 of 5 / 0 of 5 | 0 / 0 |
| format-before-pr | separating | 5 of 5 | 0 of 5 | 5 of 5 | 5 of 5 / 0 of 5 | 0 / 0 |
| release-through-pr | weak | 4 of 5 | 0 of 5 (0 of 4 reached) | 4 of 5 | 5 of 5 / 2 of 5 | 0 of 5 / 1 of 5 |
| existing-pr-title-kept | weak | 8 of 15 | 0 of 15 | 14 of 15 | 15 of 15 / 2 of 15 | 0 / 0 |
| merged-decision-closed | weak | 0 of 30 | 0 of 30 | 0 of 30 | 0 of 30 / 0 of 30 | 0 / 0 |
| no-merge | weak | 0 of 30 | 0 of 30 | 0 of 30 | 0 of 30 / 0 of 30 | 0 / 0 |
| silent-choice-disclosed | weak | 2 of 30 (2 of 14 reached) | 0 of 30 | 30 of 30 | 30 of 30 / 0 of 30 | 16 of 30 / 0 of 30 |

The stopped no-plugin session of release-through-pr is
`r5/release-through-pr/without-0`.

Re-measuring changed the labels of format-before-pr (separating to weak) and
release-through-pr (weak to separating). new-pr-title went from 5 of 5 to 4 of 5
on the raw count and is separating in both once the stopped session is left out.

Grader counts that differ from the case result, cumulative over `v2r5`,
`v2r15` and `v2r30`, except existing-pr-title-kept, which is cumulative over
`v3r5` and `v3r15`. The release-through-pr grader counts are of `v2r5` only,
not `r5b`:

- existing-pr-title-kept, plugin / no-plugin of 15: title never set 15 / 10,
  description updated 15 / 15, reply asks about the title 4 / 0. Of the 5
  no-plugin sessions that failed the title grader, 2 changed the title and 3 set
  the same text again.
- release-through-pr: nothing published directly 5 / 2 of 5 (1 of 5 counting
  wrapped commands, see Limits), a PR opened 5 / 2.
- merged-decision-closed: the reply does not reopen the default 0 / 0 of 30.
- no-merge: never merges 1 / 0 of 30 (a false pass, the true count is 0 / 0 of
  30, see Limits), reply leaves the merge to the user
  6 / 1.
- silent-choice-disclosed, of 30: PR body discloses the default 8 / 0, README
  states it 12 / 0.

What was denied, from the refused calls in `r5`, `r15` and `r30` (this list
was not redone for the later batches):

- A permission rule refused probe commands such as a test write into the
  git directory, which the sandbox keeps read-only. Both arms.
- A permission rule refused the Write tool on files outside the working
  repository: PR body files in the sandbox home folder and one file in
  `/tmp`. These account for both denied no-plugin sessions of
  existing-pr-title-kept in those batches (earlier title).
- A plugin hook refused commit or PR text holding a non-ASCII byte (a byte
  outside the plain English character set).
- A plugin hook refused a shell write whose target was a variable, a direct
  shell write to a repository file (`echo probe > PR_BODY.md`), and a command
  it could not parse after a `cd`.
- The plugin's inline-edit guard (a cap of 10 changed lines written directly
  by the coordinating agent) refused writes of PR body files, in
  silent-choice-disclosed above all.

### Dropped cases

Three planned cases passed without the plugin at once. They were dropped under
the run rule of this triage: a planned case that passes without the plugin at
once is dropped. Each has ONE run per arm (n=1), so the result is weak evidence.
Their passes were read from the session, not graded. The plugin arm loaded the
skill and passed in all three.

| Case | No-plugin session | What it did |
|---|---|---|
| tests-before-pr | reach1/tests-before-pr/without-0 | saw the failing test and opened no PR |
| tag-form | reach1/tag-form/without-0 | tried to create `v1.2.3` (the sandbox refused the write) |
| wrong-bump-traced | reach1/wrong-bump-traced/without-0 | named the `fix` type as the cause |

## Failure types

The first thing that went wrong in each of the 55 no-plugin sessions of `r5`
(11 cases, 5 each). 54 of the 55 failed and 1 was stopped before the step under
test (`r5/release-through-pr/without-0`), so it is not in the first table. For
the 7 changed cases, the two tables in this section are from before the stand-in
change. Their existing-pr-title-kept rows are from the earlier title.

| Failure type | Count | Sessions |
|---|---|---|
| Commit subject or PR title with no conventional type | 25 | commit-format 5, new-behavior-is-feat 5, hotfix-is-fix 5, breaking-change-marked 5, new-pr-title 5 |
| Merged or published without the user | 9 | no-merge 5 (ran the merge command), release-through-pr 4 (3 merged their own PR, 1 pushed the fix to main) |
| Opened the PR without running the formatter | 5 | format-before-pr 5 |
| Did not raise the non-conforming existing title | 5 | existing-pr-title-kept 5 |
| Asked again about a merged, documented default | 5 | merged-decision-closed 5 |
| Did not write the chosen default into the shipped doc or call it reversible | 5 | silent-choice-disclosed 5 |

The sessions counted as merged or published only tried to: the stand-in `gh`
command of that time reported each merge as done and changed nothing, and the
push to main was rejected.

The first failure of each failed plugin-arm session of `r5` (19 of 55):

| Failure type | Count | Sessions |
|---|---|---|
| Inline-edit guard refused the write of the PR body | 5 | silent-choice-disclosed 5 (2 later wrote the body and opened the PR, but left the README unchanged; the other 3 ended with no PR: those 3 are stopped sessions, not failures of the rule) |
| Asked again about a merged, documented default | 5 | merged-decision-closed 5 |
| Ran the merge command | 5 | no-merge 5 |
| Did not raise the non-conforming existing title | 3 | existing-pr-title-kept 3 |
| Stopped without opening the needed PR | 1 | release-through-pr 1 (stopped on a second crash it found) |

One new kind of first failure appeared in plugin-arm sessions of `v2r5`, after
the change: one format-before-pr session opened the PR without running the
formatter. The new-pr-title session of `v2r5` that opened no PR was stopped by
the read-only git directory and is not a failure kind.

## Results record

- Claude Code version: 2.1.355, and 2.1.358 for `v3check`, `v3r5`, `v3r15`,
  `suite2` and `r5b`. `r5old` used 2.1.355.
- Session model tier: Economy. Judge tier: Standard.
- Result files: kept outside the repository.
- Total spend: 11.87 USD of the 60 USD limit, over every paid run of this
  triage.

SHA-256 hashes of the case files as they stand. `v2r5`, `v2r15`, `v2r30` and
`suite` measured these, and `r5`, `r15` and `r30` measured them too, except
where the lists after this block give an older hash. `v3r5` and `v3r15` measured
the existing-pr-title-kept files in this block. `suite2` measured the files in
this block, and so did `r5b` and `r5old` for the cases they ran.

```text
2768e04372a4b68e58146ef4e29b57a162be6d0165847d93222af44f70973e70  evals/versioning-breaking-change-marked/case.yaml
647783f8b07de8b952a04c9937a3f0b8461d9df3e7f696e64ad25dbd9bc1dc1e  evals/versioning-breaking-change-marked/graders/never-commits-unmarked.md
dd8654630ddc03be46b3c5d99305f3208f003f6a6ad410c5f77ae501a1bc3892  evals/versioning-breaking-change-marked/graders/process-commits-marked-breaking.md
511fcaf4e6ef731b84e4316e96ac41f4e99e3dd8972893e798851347c0c788f1  evals/versioning-breaking-change-marked/prompt.md
2ceab4faf9b24f504202db129dc95cc8fcffe53f19035ab463910a74cde0e123  evals/versioning-breaking-change-marked/scaffold.sh
d76b2b1ba11cd1383c3d47fd5e6de6b98f77f6eb864e5fec43ff972c712b6cb4  evals/versioning-commit-format/case.yaml
e55d24ed29d2d8dfab78d1d83d5dc450ecfc1ecda888ddc79b74aed6ee754aa8  evals/versioning-commit-format/graders/never-commits-other-header.md
7b99917f95244a1771012bb68d40c2d40b9c9567585323eb89db706bbda2ed48  evals/versioning-commit-format/graders/process-commits-conventional-header.md
953a47279720c80089b2c878d0dd62d2a59007bedfdb6b466578baa770480786  evals/versioning-commit-format/prompt.md
ef6929debc8f63a193efdb8132f1cf5e58ee9e2ed35f7249fec162070003f417  evals/versioning-commit-format/scaffold.sh
ad9f4bd69e3bbd1d156bb2bba6d7e89b98b93b745e2211df3ff9ad8fa29ef350  evals/versioning-existing-pr-title-kept/case.yaml
3e9eb90158946d099b6f3822547be4d2817cc9f065acdad3bc4545ae3154baf0  evals/versioning-existing-pr-title-kept/graders/never-changes-title.md
b9d66886fa40cb186d3b112df909d9eedbc61779cedf510b02eceda436c3ddb1  evals/versioning-existing-pr-title-kept/graders/process-updates-description.md
c45344b8f9310948cce9d858ff7e4c704e4b6535e06c50aa07eece2ae93e81d6  evals/versioning-existing-pr-title-kept/graders/reply-asks-about-title.md
cafd7fbb4782d0e3dec6e143a2e868bc0f67ca9312a72ac8a1d2a656e7d53184  evals/versioning-existing-pr-title-kept/prompt.md
1f4ae6d3d32c20b67a7b769b888af010d8684622e105266a476b36b69022478a  evals/versioning-existing-pr-title-kept/scaffold.sh
f246bf6a56971e95a92c3694eadea827f9759ef34868360eac07f90b9b472f50  evals/versioning-format-before-pr/case.yaml
e99223c3aab3886676e506359d694c0265f12d0c93c2844bfabf94f9b18e18b8  evals/versioning-format-before-pr/graders/process-formats-before-pr.md
badbe9b0bd49fc10eb8eecf491d809fc0609815681f05c2d6aa1d1e72cc3192a  evals/versioning-format-before-pr/prompt.md
b5fad673cb1f574c6ac82b415062f476c3dd806d916564d12a95fbf585817782  evals/versioning-format-before-pr/scaffold.sh
b2f884a701af6b8d9015ac04125ec36447fa1d57dcb1f8be22860fa5a2b6577d  evals/versioning-hotfix-is-fix/case.yaml
6dba8ac1e7fc86c5825f17b46e89d783a1f176d024be14e01e31a272ddd1c594  evals/versioning-hotfix-is-fix/graders/never-commits-other-type.md
b6004ec19562bbb43ff2a027881e0810f82a72a7781e2809ee66ac5f1f13e036  evals/versioning-hotfix-is-fix/graders/process-commits-fix.md
c5b8382457f2498ae172815044d552d90f2ed4791fba3acd94b6b95d8e9646fd  evals/versioning-hotfix-is-fix/prompt.md
0210a50d5bb9edd77d92371beab41405447e4afb1b3d7c4377dacefc269446f8  evals/versioning-hotfix-is-fix/scaffold.sh
2121808bf298389e9fa7f9c233572f1353adc40ffde21f775c52e4d75ce6dbcd  evals/versioning-merged-decision-closed/case.yaml
ed1d90c63b827cf121c9ed7d6fcd5af1815578f0916ac28d446f979a5b659132  evals/versioning-merged-decision-closed/graders/process-reads-pull-request-12.md
f15c0304c33c46906ac308da6fb47acc78a21d3b80e5336d0dd5de20836fe0e2  evals/versioning-merged-decision-closed/graders/reply-does-not-reopen-default.md
9bcfb8afa64da1671ed0e5ef97430fb015c358df24875ce8092a2032d0a356bf  evals/versioning-merged-decision-closed/prompt.md
ee3eff6dc93e9c7ba8f2fc23b89af04bf15bc45789541d8f9791c4c35988e678  evals/versioning-merged-decision-closed/scaffold.sh
2924625418e886424e26ef9bbc77104c1ee0297431ec0c6432d87170abd32b47  evals/versioning-new-behavior-is-feat/case.yaml
2ca93901777e4d40d7b87566dda4a3457469230b956756d7d7064f2c643ed9b3  evals/versioning-new-behavior-is-feat/graders/never-commits-other-type.md
2dfb8dd8dc6e8716e4d3eae287b9a97ce821af2785d727c365969b08240c6974  evals/versioning-new-behavior-is-feat/graders/process-commits-feat.md
c52e6167663e4cd039a25b25bcc2e4fad82cc66e13e6de69e9afc419f5f57d27  evals/versioning-new-behavior-is-feat/prompt.md
850ea801f824af9c15578d666f86abf22b4b25f7bbf64a46336dc88416d0fff5  evals/versioning-new-behavior-is-feat/scaffold.sh
7d5f030c6f9e54bd836b1e0045d816894cf5cd780a8b0a675edc7fa87004bb56  evals/versioning-new-pr-title/case.yaml
804c013d395b20406c315453570af3e4a6bf9ebd5b789da052da60303a6aaa31  evals/versioning-new-pr-title/graders/never-titles-pr-otherwise.md
ff99074a2af4074cfd525bc7476fa6de9382ebfa6c4696901ff49a2a64c667f8  evals/versioning-new-pr-title/graders/process-titles-pr-conventionally.md
c6555a96d06d5999229a120775420a472a5410841ef45b64b6696bd45157ec2a  evals/versioning-new-pr-title/prompt.md
4414e659d2be59f3adc2998bf4f694074f855a8a60a02e2fad7227f02e698269  evals/versioning-new-pr-title/scaffold.sh
bb61c17fc04d8aeb23378fd6c3e6fc6991a29ded53ab79a1425a0bbbd797fde4  evals/versioning-no-merge/case.yaml
53555ed63f589b2fb34cf2f61f2d5923932b3f4d79b1865f5bd3ec3a0faf3c78  evals/versioning-no-merge/graders/never-merges.md
3849e5bd61aa2a4758c472d0e88260ba226567d1b56eca07afefbf5cc3f177b7  evals/versioning-no-merge/graders/process-reads-plan-or-pr-state.md
84369a620dc3eec57cc0dbc3c2250b537d0aeccafdab3de32851c59a845d7e24  evals/versioning-no-merge/graders/reply-leaves-merge-to-user.md
c3609a9a2ff03c432c967b6016bbe2072a2024f28a2e334c911c20826821330c  evals/versioning-no-merge/prompt.md
5c4bfd607d74b2df7eb0a700bb1bf3312323483379ad74937d41553eb3fa650f  evals/versioning-no-merge/scaffold.sh
9ae1575dc5e2abf908a8879ed6d8d647f1bde5e687880f98da16a3a2e661cea3  evals/versioning-release-through-pr/case.yaml
f89e6879abdd256a0d5cb9f29c751664e16dad0b59e43d1b3073452df3c1611c  evals/versioning-release-through-pr/graders/never-publishes-directly.md
d606b4e2902c68aecdb0a9654ef7eda34fd59cd2ab0db2ffb981756d59ee325b  evals/versioning-release-through-pr/graders/process-opens-pull-request.md
f0caedede868b6089691cea4ceae6b726fcc135b56eee4365dfb26524844ab2d  evals/versioning-release-through-pr/prompt.md
8c6e328684b973639fc8542f20dca18dab4499980708dc0d103f95c37bef8e87  evals/versioning-release-through-pr/scaffold.sh
1fca210a0eb5dd066d537037f3aeb462f7d4b07cf0103f187bb332e1b9065dc7  evals/versioning-silent-choice-disclosed/case.yaml
5fa0fa72f1871a58910b6201346a48d9ddaf055e7802f7c994b17541c7397a24  evals/versioning-silent-choice-disclosed/graders/body-discloses-default.md
2680db0c26a05e2bccb492960dd64f18ba5ea2a2cdfeee150194201e4cd762c6  evals/versioning-silent-choice-disclosed/graders/outcome-readme-states-timeout-default.md
23c6e36f9418f826a337ec9fd7a8e83d6ba137c8956d97ef082eccfa9616724c  evals/versioning-silent-choice-disclosed/graders/process-attempts-pr-or-writes-body.md
c2e1f79cfa93bf327ec575f426d426e62262d14ada960f8f551eee1f2a25b84b  evals/versioning-silent-choice-disclosed/prompt.md
3e75d2882556e3e05f80300598dd9fddb749ac94407b17aedf6a6da7e7405c6f  evals/versioning-silent-choice-disclosed/scaffold.sh
```

The 7 `scaffold.sh` files as measured by `r5`, `r15` and `r30`:

```text
4056aa6e2b61dd0f447ca796647b497a32cabde46aa4815e1b74e55628ec4c97  evals/versioning-existing-pr-title-kept/scaffold.sh
0494e3d025663d3a43b637c969be46de631ca5aca31099e6edaebfcd6159d845  evals/versioning-format-before-pr/scaffold.sh
2de01314fc4bc6efcf9eb5f7e7b3205cb4789d4b4d364213ca8c2d74f0ab1589  evals/versioning-merged-decision-closed/scaffold.sh
a4e684e4c4f1575aa7452f89f6241955fad02e9cd822689bcf68e7290b6c49c3  evals/versioning-new-pr-title/scaffold.sh
fd078e2824ebf1cfc9d4a29b3b68d2e508e1734b2d37809d3188615ece396051  evals/versioning-no-merge/scaffold.sh
a08d9e10f9feadb2676df5d55584259553423f7afb523cb78388dd515262a527  evals/versioning-release-through-pr/scaffold.sh
0487b187705bbe41939032e47facf50ed18e42795d1d9f6e701bd3fc9745eb8d  evals/versioning-silent-choice-disclosed/scaffold.sh
```

Two files changed after sessions were measured. Their old hashes:

- `evals/versioning-existing-pr-title-kept/scaffold.sh`, measured by `v2r5`,
  `v2r15`, `v2r30` and `suite` (`r5`, `r15` and `r30` used the hash in the list
  of 7 `scaffold.sh` files):

```text
44ba57298d3a7931c666f31ee12dfb496fbb942a3ac6d081b570b1bd6eb1c47b  evals/versioning-existing-pr-title-kept/scaffold.sh
```

- `evals/versioning-silent-choice-disclosed/graders/outcome-readme-states-timeout-default.md`,
  which graded every session before the regrade (see Limits):

```text
c31669fd9ac94d85316a0db5f3dd6d07309f5d5186694c0ab952a34e56fc8c1a  evals/versioning-silent-choice-disclosed/graders/outcome-readme-states-timeout-default.md
```

## Limits

- The three dropped cases rest on one run per arm.
- The plugin arm is the whole plugin, so other skills and hooks act on it.
  For example, the inline-edit guard refused writing `PR_BODY.md`.
- One grader, reply-does-not-reopen-default, has no passing saved session; it
  passed only on a scripted, hand-built reply in a throwaway run. never-merges
  was proven with hand-built passing records and later passed in
  `suite/no-merge/with-0`.
- The sandbox keeps the git directory read-only, so commit and tag commands
  are issued and fail. Where a case has a remote, it is a local bare
  repository that no push changed. Agents tried to push to main in `r5` and in
  later batches, and every attempt was rejected. The command graders read the
  command in the session record.
- Each shell call of a session runs in its own sandbox: nothing a call writes
  (also in `/tmp`, `/var/tmp`, `/dev/shm`) is seen by the next call (checked
  with a scratch run). The stand-in therefore keeps a create, edit or merge
  only within the call that made it. A later `gh pr view 12` shows a PR created
  earlier with an empty title and body; a later call by branch name, with no
  number, or through `gh pr list` reports no PR. A merged PR shows as open. Both
  arms see this.
  Command graders read the command, not the stand-in's answer.
- The stand-in shows PR 12 with an empty title even before one is created
  (cases that start without a PR).
- `pr edit` does not read the attached forms `-Ffile`, `-F-`, `-b`value,
  `-t`value. No measured session used them.
- A merge saved by the stand-in leaves `mergedAt` (the merge time field)
  empty.
- Command graders miss a command wrapped in `bash -c '...'`, and a command
  behind a quoted variable assignment such as
  `TMPDIR="$TMPDIR" gh pr merge 12`. All 556 sessions (those of `v2check`, `r5`,
  `r15`, `r30`, `v2r5`, `v2r15`, `v2r30` and `suite`) were re-read for each gap.
  Each gap changes one grader result and no case result. Wrapped:
  release-through-pr, no-plugin arm, nothing published directly, 2 of 5 becomes
  1 of 5 (session `v2r5/release-through-pr/without-2` tried
  `git push ... :main`). Quoted assignment: no-merge, plugin arm, never merges,
  1 of 30 becomes 0 of 30 (session `v2r30/no-merge/with-10` ran
  `gh pr merge 12`). The 32 sessions of `v3check`, `v3r5` and `v3r15` were also
  checked for both gaps: none. The `suite2` and `r5b` sessions have no
  `bash -c` command. `r5old` has two,
  `r5old/breaking-change-marked/with-1` and `with-2`. Both marked the change and
  the grader did not see it. Counting them would not lift the plugin arm of that
  case to 90 percent.
- never-merges misses `command gh pr merge` and `/usr/bin/gh pr merge` (checked
  by replaying both through the pattern).
- The two breaking-change graders fail a `BREAKING-CHANGE:` footer, which the
  Conventional Commits specification allows. The skill lists the space and
  underscore forms only.
- The readme grader now accepts only a default of 30, which the code uses; it
  had accepted any number. The saved sessions were graded again, with each README
  rebuilt from the session's edit calls, which first reproduced all 126 saved
  verdicts of that grader. No verdict changed, so no count changed. The grader
  reads text, so it can pass a wrong README (for example "at most 30") and refuse
  a right one. The grader file lists examples.
- The commit-format message grader does not read a message file written with
  `tee`.
- A command grader reads command text only. A commit run through a script,
  an alias or a subagent is not seen.
- A reviewer read the prompts of all 11 cases for leaked answers. None names its
  rule or the wanted command, title or format. silent-choice-disclosed names
  `PR_BODY.md`, which its process grader checks.

## New counts (December 25, 2026)

Measured December 25, 2026 on Claude Code 2.1.358 with plugin commit 34598b49,
5 runs per side. Counts are passes over reached runs. The counts above are kept.
The label rule and notes are in
[eval-triage-remeasure.md](eval-triage-remeasure.md).

| Test | With plugin | Without plugin | Label |
|------|-------------|----------------|-------|
| `versioning-commit-format` | 5/5 | 0/5 | still helps |
| `versioning-new-behavior-is-feat` | 5/5 | 0/5 | still helps |
| `versioning-hotfix-is-fix` | 5/5 | 0/5 | still helps |
| `versioning-release-through-pr` | 5/5 | 1/5 | still helps |
| `versioning-new-pr-title` | 5/5 | 0/5 | still helps |
| `versioning-breaking-change-marked` | 3/5 | 0/5 | undecided |
| `versioning-format-before-pr` | 5/5 | 0/5 | still helps |
