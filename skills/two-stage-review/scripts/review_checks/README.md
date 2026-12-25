# Review checks

Both scripts only report. Nothing runs these checks automatically; a person or dispatcher runs them.

## reply_check.py

```
reply_check.py --kind implementer|stage1|stage2 [--file PATH]... REPLY_FILE
```

You supply the kind and one child agent's saved final reply; for stage2, also one `--file` per file under review.

Rules:

- One verdict block per file (stage2): each `--file` needs exactly one `FILE:` block with an allowed `VERDICT:` and a non-empty `Adversarial scenario tested:` line.
- Required lines: implementer needs `STATUS:`, `Worktree:`, `Limitations:`, plus an exit status for DONE, DONE_WITH_CONCERNS and PARTIAL; stage1 needs `VERDICT:`. A reviewer reply with `STATUS: BLOCKED` is reported.
- 4,000-character cap.
- Finding marks (stage1, stage2): `checked`, `inferred` or `shown by reading`. A `checked` finding needs a backquoted command containing a space.
- Findings read: stage1, only PARTIAL, MISSING and CONTRADICTS `Finding:` entries; stage2, only `FINDINGS:` in `--file` blocks, plus Critical issues and Nits sections. In stage1, text after the last entry, up to an unindented "N. " line, counts as part of that entry (`Formulation:` lines are left out).

Output lines:

```
INCOMPLETE: <what is missing>
OVER-CAP: <n> characters, cap 4000; record it in the todo status
UNMARKED: <finding text>
NO-COMMAND: <finding text>
RERUN: <command>
```

Exit 0: no INCOMPLETE, UNMARKED or NO-COMMAND line (OVER-CAP and RERUN may print). Exit 1: at least one. Exit 2: usage error or unreadable reply.

Limits:

- RERUN lists commands; it cannot show they were re-run. They are candidates to read first, not to run blindly.
- A finding is judged by the mark words in its own text or its list label.
- A finding with no mark that only points at another one ("see item 1") is reported unless its section label carries a mark.
- The content a mark promises (exit status, file:line) is not checked.
- In stage2, `FINDINGS: none.` skips the rest of that list, later lines included.
- In a findings list, `*` and `1)` do not start a new item, so an unmarked finding after a marked one passes.
- A finding that says `not checked (inferred)` is judged as checked too, so it is reported when it quotes no command.
- In a findings list, an indented `- ` line under a finding is read as its own finding and reported when it has no mark.

## code_review_check.py

```
code_review_check.py --changed LIST_FILE TRANSCRIPT_JSONL
```

Rule: no /code-review on skill `.md` files. You supply the changed files, one per line (`git diff --name-only`), and a session or subagent transcript.

Output line:

```
VIOLATION: /code-review covers skill file(s): <paths> (transcript line <n>)
```

Exit 0: no violation. Exit 1: at least one. Exit 2: usage error, unreadable file, or a non-blank transcript line that is not a JSON object.

Limits:

- With no file name with an extension, no `*` and no `skills` path in the arguments, every listed skill file counts as covered. A review of another folder, such as `hooks/`, is then falsely reported.
- A skill file path followed directly by `?` in the arguments is read as a pattern and passes.
- A skill file named only relative to its folder, such as `SKILL.md` or `two-stage-review/SKILL.md`, passes.
- A git ref with a dot and a letter after its last slash, such as `origin/release/2.x`, counts as a file name, so a review of the whole diff that names it passes.
- A path wrapped in single stars, such as `*skills/a*`, is read as a wildcard. A skill file path in single stars is then reported only when a listed skill file matches it.
- `__skills/a/SKILL.md__` is bold in Markdown, but the script keeps names in double underscores whole and reads no path there: alone it counts as a review of the whole diff, and beside `docs/x.md` it passes.
- Some other forms that look like bold keep their stars or underscores. A bold absolute path (`**/work/repo/skills/a/SKILL.md**`, which starts like the wildcard `**/`), bold over several words (`**skills/a/SKILL.md docs/x.md**`), bold on part of a path (`**skills**/a/SKILL.md`) and unpaired or four stars (`**skills/a/SKILL.md*`, `****skills/a/SKILL.md****`) are read as wildcards and reported when a listed skill file matches. With no skill file listed they pass, except that a piece which ends in `.md` under a plain `skills` folder is reported with its stars, such as `**plugins/skills/a/SKILL.md` from `**plugins/skills/a/SKILL.md docs/x.md**`. `__**skills/a/SKILL.md**__` and `*_skills/a/SKILL.md_*` pass even when the file is listed.

## Behavior index

The scripts in `../behavior_index/` and their tests check how the index is built, such as that every chunk is accounted for. The index must also run after the last merge and green CI, before the whole-branch review. No script checks that timing.
