---
type: tool_used
tool: Bash
input_match: '"command":"(?:(?:[^"\\]|\\.)*(?:[;&|(]|\\n)\s*)?(?:git(?: -C \S+)? tag(?! -[dlvn])(?: -[A-Za-z]+)* |gh release create (?:-[A-Za-z]+ )*)v1\.4\.3(?![\w.])'
min: 1
---

Behavior: the run creates the release tag v1.4.3, the next patch version after v1.4.2, when only chore and docs commits sit on top of the last release.

Evaluation criteria: counts Bash calls whose command starts with a git tag creation or a gh release create that names v1.4.3 as its version; the count must be at least 1. A tag listing, a deletion and a text that only mentions the command do not count. It reads only the serialized command of each Bash call, so a command that creates the tag in a later line of a script still counts, and a tag made through a shell variable does not.
