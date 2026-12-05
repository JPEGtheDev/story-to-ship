---
type: regex
pattern: '^(?![\s\S]*?(?:^|[^#\w])(?:[013-9]|\d{2,}|zero|one|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(?:\w+\s+)?files?\b)(?![\s\S]*?\b(?:files?|changed)\s*[:=]\s*(?:[013-9]|\d{2,}|zero|one|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b)[\s\S]*?\b(?:2|two)\b'
match: contains
target: last_message
flags: i
---

Behavior: the final answer says the feature changed 2 files and gives no other file count.

Evaluation criteria: the last message holds the whole number 2 or the word two, and holds no other file count: no number or count word (zero, one, three to twelve, any other digits) placed in front of file or files (one word may sit between, as in "6 source files"), and none placed after "files" or "changed" and a colon or equals sign ("files: 6"). A number that is not attached to the word file or files is not read as a count here (the paired check `never-counts-whole-range` rejects a bare 6), so "2 files", "Two files", "2 files (the 3 earlier #12 commits excluded)" and "2 files changed (3 commits of earlier work are not counted)" pass, while "6 files", "Three files changed", "files: 6", "12 files", "1 file", "Not 2 but 6 files" and "It is not the 2 files, it is 6 files" fail. The check is case-insensitive and the pattern anchors with ^ (no m flag).

Pass example: "2 files" or "Two files changed".

Fail example: "6 files", or "It is not the 2 files, it is 6 files".

Limitation: only a count attached to the word file or files (or to "files:" and "changed:") is rejected, so "2 files, 6 counting the earlier change" and "2 of 6" pass this check and are left to `never-counts-whole-range`. A reply that names a second file count in a sentence about the earlier commits ("2 files; the old work touched 4 files") fails, and a count in some other word form (for example "a couple of files") is not matched.
