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
  only when nothing on the next line continues the sentence.

## Evidence
One piece anywhere in the message exempts every hit, even inside code or a quote:
- a fenced block with non-blank content, closed or not
- `exit N`, `exit code N`, `exit status N`
- `N passed`, `N failed`, `N failures`, `N test(s) failed`, `Ran N test(s)`, `N test(s) run|ran`

## Mentions and known misses
Skipped as mentions: fenced blocks, inline code spans, double-quoted spans on one line
(straight or curly), and lines starting with `>`. It prefers missing a phrase over flagging a
correct message, so it also misses a claim beside unrelated evidence or worded another way.

## Why it is not wired in
- Not a runtime hook: a shipped Stop hook would add behavior for every plugin user, and a repo-local
  Stop hook would report on only this repository's sessions and is new behavior nobody asked for.
- `tools/pre_pr_check` does not call it: that would change what that check reports, which was not
  asked for.
- `hooks/outbound-hygiene-guard.sh` already denies "should work" and "that should do it", with or
  without evidence, in `git commit`, `gh pr create|edit|comment` and `gh issue create|comment`.
