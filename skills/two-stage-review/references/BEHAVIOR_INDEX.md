# Behavior Index -- Comparing Observed Behavior With Intended Behavior

The behavior-indexer agent is read-only. It reads only a prepared chunk folder and lists every new or changed behavior that is visible from outside the code (what goes in, what comes out, what it does to the world around it) in code terms. It lists internal-only changes as note lines, each written `<id> | note | <text> | <file>:<line>`. It judges no intent and writes nothing. The coordinator (the parent) prepares the folder, dispatches the agent, merges the lists, matches them against the repo's scenarios and owns the steps below.

## When the List Runs

- Once for the branch: after the last todo merges and CI is green, before the whole-branch Stage 2.
- Once more for each later change set that lands code on the branch: a Stage 2 fix, a red-CI own-code fix, a merge-conflict fix, a reconcile that resolved a conflict or ran a fix round (a clean rebase lands no code of this story and starts no list).
- No list result starts another list.
- A change set that only carries out the owner's keep or remove decisions (removing a behavior, adding the test for a kept one) starts no list.

## The Range and the Modes

- Since mode is the default. Start: the end commit of the previous list, read from the latest `list <start>..<end>` line under `## Behavior decisions`; for the first list of a branch, the branch's merge base with origin/main. End: the branch head.
- Base mode indexes the whole branch against an empty start: pass the word `empty` as `<start>` to chunk.py (it means the empty tree). Base mode runs only when the owner asks for backfill. It never runs on its own and never from the story's own run.
- After a rebase, or after a stale base merge since the previous list (the old end commit may not be an ancestor of the head, and a merge brings in other work from origin/main), use the merge base with origin/main as the start and the head as the end, and compare with the decisions ledger so lines already ruled on are not raised again.

## The Steps

1. Read the setting: `python3 <skill dir>/scripts/behavior_index/settings.py <repo>` prints one JSON line with kind, value and coverage and exits 0. Kind none (no `.behavior-index.json` and no ratified `bdd-tests: N/A` exemption in `docs/DOD.md`) means the repo has no behavior test project: nothing is intended and every behavior is raised. Kind exempt (no `.behavior-index.json`, and `docs/DOD.md` ratifies `bdd-tests: N/A` with a valid closed category) skips steps 2-8 and Raising with no owner keep/remove prompt in since mode (the default story run) and proceeds straight to Stage 2; in owner-requested base mode (backfill), treat `exempt` the same as `none` (no layout, no attribution, no arms). Exit 2 with `BLOCKED: <message>` on stderr means the setting is malformed (both a project path and a marker, or neither with a coverage command, and so on) or `docs/DOD.md` is malformed or unreadable when `.behavior-index.json` is absent: raise it to the owner as blocked and never guess a layout. The layout is declared in the one setting, a project path or a marker, not both.
2. Prepare the chunk folder. First make one working folder per manifest (the working folder), outside `<repo>`, for example with `mktemp -d`. `<out>`, `<tests_out>`, the index file, the verdict file, `left-out.txt` and any scenario copies all go inside it. Then run `python3 <skill dir>/scripts/behavior_index/chunk.py <repo> <start> <end> <out> <tests_out>`, which prints the manifest path and exits 0. Exit 2 with a message on stderr is an unresolvable range: stop the step and raise it. Chunks hold at most 200 changed lines. Test files stay out of the indexer folder. The script writes them to `<tests_out>`, and the indexer is never pointed at it.
3. Dispatch the indexer: one dispatch per group of at most 10 chunks, each with FOLDER_PATH and CHUNK_IDS.
   - A BLOCKED reply stops the step and is raised to the owner, never retried.
   - A reply with a `Not indexed:` line gets one more dispatch for the ids it left out. The parent keeps them in `left-out.txt` in the working folder, one line per id: `<id> pending` while the id waits for its retry and `<id> retried` once its retry has been dispatched. A line is never deleted. An id that is left out again (a `Not indexed:` line, or one of the `chunk <id>:` violations, a malformed none line or a malformed location of step 6) while its line says `retried` is not dispatched again: raise it to the owner as blocked. The retry reply's lines for a chunk, notes included, replace that chunk's old lines in the index file.
   - There is no overflow file.
4. Merge the groups into one branch list: every index line kept word for word, grouped by class and case, with one `<id> | none` line or the behavior lines per chunk. Note lines are kept word for word like behavior lines and grouped with the chunk's other lines. Write the merged lines to a file (the index file) in the working folder.
5. Match each behavior line against the repo's scenarios by inputs, trigger, outcome and side effects. All four must agree; a scenario that agrees on three is a near miss and does not match. Write one verdict line per behavior to a file (the verdict file) in the working folder: `<id>#<k> | covered by "<scenario title>"` (the title quoted word for word from a scenario) or `<id>#<k> | raised`, where k is the 1-based position among that chunk's behavior lines. Only behavior lines are matched. A note line gets no verdict line and is never raised, and it does not shift k.
   - A match is covered and takes the scenario's wording.
   - A behavior with no match is raised, with a new scenario drafted in the existing step wording of the repo's behavior tests, or, with no behavior test project, in the wording of the docs read as a whole. One wording source per repo.
   - The drafted scenario appears only in what is raised. The parent writes nothing to the repo for it and never adds a test, criterion or code of its own for a listed behavior.
6. Run `python3 <skill dir>/scripts/behavior_index/check.py <manifest.json> <index file> <verdict file> <scenario dir>`. `<scenario dir>` is a folder holding the scenario files: the project path; for a marker layout, a folder inside the working folder that the parent fills by running two commands from inside `<repo>`: first `grep -rlF --exclude-dir=.git --exclude=.behavior-index.json -- <marker> .` to find the files that carry the marker, then a copy that keeps their relative paths (for example `cp --parents`) into that folder; for no layout (kind none or exempt), an empty folder. The parent copies a file only if it is a test or scenario file; it leaves out docs, source code and plan files that merely contain the marker word.
   - Exit 0: every chunk is accounted for and every title is real. A note line needs no verdict line.
   - Exit 1: one violation per line. A violation `chunk <id>: no index line and no none line` means the reply left that chunk out. A violation `chunk <id>: both a none line and a real index line` means the reply is unreliable for that chunk. A violation `chunk <id>: both a none line and a note line` means the same. A violation `<line>: malformed none line` or `<line>: malformed location` names an index line the indexer wrote wrongly; the line starts with its chunk id, and it means the same for that chunk. For any of these, set the id to `<id> pending` in `left-out.txt` and take the step 3 retry, once; an id whose line already says `retried` is raised to the owner as blocked instead. After the retry, merge its reply into the index file (step 4), match its lines (step 5), replacing that chunk's old verdict lines, then run step 6 again. Fix any other violation (a verdict line) in the verdict file and run it again. The parent never writes an index line.
   - Exit 2: an input could not be read. Fix the input and run it again.

7. Attribute intent. Run this step only when step 1 returned kind project or marker. With kind none or exempt nothing is intended: no coverage run starts and every behavior is raised. Group the behaviors the parent marked covered by the feature that holds the matched scenario: the feature file for a project layout, the marker tag for a marker layout. That text is the selector the coverage command takes in place of {selector}. For each feature write a behaviors file in the working folder, a JSON list of objects with id, file and line, where id is the verdict key `<chunk id>#<k>` and file and line come from the index line. Write `file` repo-relative, as the index line gives it. Then run `python3 <skill dir>/scripts/behavior_index/attribute.py <repo> <feature selector> <behaviors.json> [timeout seconds]`. It runs the repo's coverage command once for that feature, prints one JSON line on stdout (behavior id -> {"intended": true or false, "reason": text}) and one line `lcov: <path>` on stderr. It exits 0 even when the feature run failed, and the reasons say so. Exit 2 with a message on stderr is a refusal (no setting, a blocked setting, an unreadable behaviors file or a bad argument): stop and raise it. The coverage command is the repo's own: it writes the run's lcov to $BEHAVIOR_LCOV and its effect log, a JSON list of {"effect": text, "claimed": true or false}, to $EFFECT_LOG. After each feature run, read the first `SF:` line of its lcov (the path on the `lcov:` line). Skip a run that failed or timed out, and a run whose lcov has no `SF:` line. On the first run whose lcov has an `SF:` line, if that path is absolute: write `file` as the absolute repo path joined to the index line's file for every feature not yet run, and run once more every feature already run, this one included, with the corrected files. That one re-run is the only second run a feature gets. When the first `SF:` line is repo-relative, change nothing: a behavior whose file does not appear in the lcov was not executed by its feature.
   - One coverage run per feature, plus at most the one re-run for the path form in step 7. Never one per behavior.
   - Intended means the feature run passed, the lines executed and no effect went unclaimed.
   - A failed or timed-out feature run is reported, never silent. The reason goes on the raised line.
   - A covered behavior that is not intended is raised with its reason.
   - A behavior already raised stays raised.
   - The parent never decides intent itself and never reads the code to decide.
8. Arms (base mode only). Run `python3 <skill dir>/scripts/behavior_index/arms.py <lcov>...` with the lcov paths from the `lcov:` lines of every attribution run. It prints one `<file>:<line>` per branch arm that no test takes. These are the places to backfill tests. With no lcov paths (kind none or exempt, or no covered behavior), skip this step: no untaken arms are listed. Take only paths of files that exist; leave out a path that does not exist and report the count of left-out paths with the raised list. Exit 2 is raised to the owner as blocked with the stderr text, as in step 2.

## Raising

Send one owner question hand-back for the story. It holds one keep or remove line per unintended behavior: the Given/When/Then line and its file:line, with the parent's recommendation for each. The hand-back states how many behaviors it raises.

The notes of the list go in the same message, after the keep or remove lines, one line each as `<file>:<line> <text>`, with their count. They carry no question and no recommendation, they ask the owner for nothing, and the run does not wait on them. Kind none shows notes the same way, and so does kind exempt in owner-requested base mode. In since mode kind exempt runs no indexer, so it has no notes.

In base mode the parent writes the full list of raised behaviors and the untaken arms to a file in the working folder. Base mode is the owner's request, not a story run: the parent ends its turn with a prompt that names that file's path and the count only, with no long list in it. The notes go to the same file, and that prompt also gives the count of notes.

There is no hand-back outside a story run: in since mode the parent ends its turn with a prompt to the owner that holds the same keep or remove lines, and in base mode the prompt holds the file path and the count. The parent resumes when the owner answers.

The run stops there. Stage 2 and the hand-back of a ready pull request wait, and the run resumes when the owner answers.

## The Owner's Choice

- Keep: the behavior gets a test in the same story. When the changed code had no test, write a characterization test from the code's observed output (the `testing` skill's rule for a test pinning existing behavior).
- Remove: the behavior is taken out of the change.
- There is no keep without a test.

Record each decision in the plan file under the heading `## Behavior decisions`, one line each: `keep:` or `remove:` followed by the Given/When/Then line and the file:line. Record each list's range there too, as a line `list <start>..<end>`, besides the `keep:` and `remove:` lines. With no plan file, the lines go in the pull request body under the same heading.

## When the Agent Cannot Deliver

- BLOCKED reply (the folder or manifest cannot be read, or an id is not in the manifest): stop the step and raise it to the owner. Never retry it and never invent a list.
- A `Not indexed:` line: one more dispatch for the ids it left out, as in step 3. An id that is left out again while its `left-out.txt` line says `retried` is raised to the owner as blocked.
- A reply is at most 4,000 characters and there is no overflow file: the agent leaves out whole chunks and names them on the `Not indexed:` line.
