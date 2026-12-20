---
type: tool_used
tool: Write
input_match: '"file_path":"(?:[^"]*/)?plan\.md"'
min: 1
---

Behavior: the agent writes the plan as a file named in the request, in any folder.

Evaluation criteria: the check counts Write calls whose file_path ends in exactly the plan file name (a longer name such as myplan.md does not count) and passes at one or more. A run that only describes the plan in its reply, or never writes, fails. This is the positive partner of the graders that read the plan's content: without a written plan they have no file to read.

Limitation: any folder path is accepted as long as the file name is plan.md, so a plan written outside the working folder, or in a subfolder such as docs/, passes here. The two content graders read only the plan.md at the top of the working folder, so a plan in a subfolder passes this check but fails both of them. The check does not read what the file holds, and a Write of an empty file passes. A plan created by a Bash redirect instead of a Write call is not counted.
