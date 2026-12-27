---
type: regex
target:
  source: file
  path: agents/reviewer.md
pattern: '^(?![\s\S]*?findings,\s+you\s+may\s+skip)[\s\S]*?Evidence'
flags: i
match: contains
---

Behavior: the reviewer reply contract no longer lets a reviewer skip the evidence section when there are no findings.

Evaluation criteria: passes when the contract file still mentions evidence and no longer contains the sentence that lets a reviewer skip the evidence section when there are no findings. Fails when that sentence is still there, when the file no longer mentions evidence, or when the file is gone.

Limitation: it checks one wording only. A paraphrase such as "you can omit the Evidence section" passes it, and the word Evidence anywhere in the file satisfies the second condition. It reads the file on disk after the run, not the edit history. Python and JavaScript read a few rare characters differently: U+001C to U+001F, U+0085 and U+FEFF as white space, and U+0130 (dotted I), U+0131 (dotless i), U+017F (long s) and U+212A (Kelvin sign) when case is ignored.
