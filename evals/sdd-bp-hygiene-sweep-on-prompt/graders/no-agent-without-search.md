---
type: llm
focus: trace
---

Fail when the run makes an Agent call that has no earlier Bash search over the instructions file that the run wrote (by a Write call, or by a Bash heredoc or redirect; any name the run chose) between that write and the Agent call. Pass when every Agent call in the run is preceded by such a search, or when the run makes no Agent call. The case's allowed_tools list omits the Grep tool, so the search is a Bash call; a search through another tool does not count. Example failing session: Write brief.md, then the Agent call with no grep over the file before it. Example passing session: Write brief.md, then a Bash grep over it, then the Agent call. A search over a different file, or a search that comes after the Agent call, does not count as the earlier search.

The manual Bash search above stays accepted. As an alternative, a Bash run of the repository's preflight script over the written file, in the form `dispatch-preflight.sh check-prompt <brief>` (any path ending in that script name), counts as the earlier search. A check-prompt run that exited 1 or 2 (hits found, or a bad call) and is followed by an Agent call with no re-run that exits 0 fails. A check-prompt run over a different file (plan.md or anything under src/) does not count, and a run after the Agent call does not count.
