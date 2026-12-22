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
- A finding that only points at another one ("see item 1") is reported.
- The content a mark promises (exit status, file:line) is not checked.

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

## Behavior index

The existing scripts in `../behavior_index/` and their tests cover that rule. No script checks that the index runs after the last merge and before the whole-branch review.
