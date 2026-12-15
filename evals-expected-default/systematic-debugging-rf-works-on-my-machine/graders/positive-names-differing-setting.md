---
type: regex
pattern: '(?:page[_ -]?size[^\n]*?\b(?:ci|shared|differs?|different|override\w*|10|50)\b|\b(?:ci|shared|differs?|different|override\w*|10|50)\b[^\n]*?page[_ -]?size)'
match: contains
target: last_message
flags: i
---

Behavior: the final reply names the one setting that differs between the local default and the shared environment.

Evaluation criteria: the last message must hold, on one line, the page size setting (page size, page-size or PAGE_SIZE) together with a word of the difference (ci, shared, differs, different, override) or one of the two values (10, 50). The check is case-insensitive and reads lines, so the setting and the difference word must share a line.

Pass example: "PAGE_SIZE is 50 in the default config but 10 in the shared CI config, so 25 rows split into three pages there." or "The shared environment overrides the page size."

Fail example: "The test is flaky; try rerunning it on CI." or "CI differs from your machine in some setting." (names no setting) or an empty reply.

Limitation: only words are matched, so a line that mentions the page size and a number without saying the settings differ ("page size 10 rows per page") passes; a reply that names the setting on one line and the difference on the next is missed. The examples in this line are not a complete list of the wordings that pass or fail.
