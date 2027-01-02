---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[ \t#*_>-]*Reasoning[ \t*_]*(?::|(?=\r?$))[ \t*_`]*(?:\r?\n[ \t]*(?:\r?\n[ \t]*)?(?:[*>-][ \t]+)?(?!(?:Size|Recommended|Priority|Type|Depends)(?![a-z])))?(?![(\"''`]?(?:TBD|TBA|TODO|N/A|pending|to be (?:added|determined|filled|estimated)|will (?:be )?add)(?![a-z]))[(\"''`]?[A-Za-z0-9]'
flags: 'mi'
match: contains
---

Behavior: the saved story gives a reason for its size.

Evaluation criteria: passes when a Reasoning label of the story file is followed by words, on its line or within the two lines after it, that are not a placeholder.

Limitation: Text that starts with a square or angle bracket, or on a later line with bold marks or a field name such as Size, can be missed. A reason under another label can be missed. Filler, or other text below an empty label, can be counted.
