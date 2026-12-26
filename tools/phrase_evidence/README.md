# phrase_evidence

Reports confidence phrases and bare "Done"/"Works" sentences in a message with no evidence.

## Usage
`python3 tools/phrase_evidence/phrase_evidence.py [FILE ...]`
Each file is one message. With no file, or with `-`, the message is read from standard input.
Arguments must be regular files: a process substitution is not one and exits 2, so pipe it instead.

## Exit codes
- 0: no hit
- 1: at least one hit, printed as `<name>:<line>: "<phrase>" has no evidence in this message`
- 2: an argument is not a readable regular file (the others are still scanned; 2 wins)

## The five phrases
- "should work", "that should do it" and "i'm confident": the first three of the shared list
  in `tools/context_measure`.
- "Done" and "Works", only when the word stands alone as a sentence. All-caps `DONE` is not
  flagged, and neither are headings or table rows. Without a closing . or ! the word counts
  only when nothing on the next line continues the sentence, or the line ends in two spaces.

## Evidence
One piece anywhere in the message exempts every hit. A written result counts inside code or a
quote too, and may wrap over one line break (a blank line ends it). A fence is recognized only
when it starts its own line (indented is fine), not after `>` or a list marker.

- a fenced block with non-blank content, closed or not
- `exit N`, `exit code N`, `exit status N`, `exited N`, `exited with code N`,
  `exited with status N`; a colon may follow `code` or `status`, as in `Exit code: 0`
- `N passed`, `N failed`, `N failures`, `N test(s) passed`, `N test(s) failed`,
  `Ran N test(s)`, `N test(s) run|ran`

## Mentions and known misses
Skipped as mentions: fenced blocks, inline code spans, double-quoted spans on one line
(straight or curly), and lines starting with `>`. It prefers missing a phrase over flagging a
correct message, so it also misses a claim beside unrelated evidence or worded another way.

Known misses, none of them reported:
- `should **work**` and `I'm **confident**`
- `*Done.*`, `__Done__`, `Done!!` and `- [x] Done`
- `Done` next to an emoji with no period (`Done.` followed by a space and an emoji is reported)

One known limit goes the other way: backticks or emphasis between the words of a result, as in
``Exit code: `0` ``, `**Exit code:** 0` or `3 tests **passed**`, stop it counting, so the message
is still reported.

## Why it is not wired in
- Not a runtime hook: a shipped Stop hook would add behavior for every plugin user, and a repo-local
  Stop hook would report on only this repository's sessions.
- `tools/pre_pr_check` does not call it: that would change what that check reports.
- `hooks/outbound-hygiene-guard.sh` already denies "should work", "that should do it" and "probably passes" in
  `git commit`, `gh pr create|edit|comment` and `gh issue create|comment|edit`. It denies "I'm confident" too,
  but by its own rule: only a file.ext:line, or a non-blank backtick span without the phrase, on a line it occupies counts.
