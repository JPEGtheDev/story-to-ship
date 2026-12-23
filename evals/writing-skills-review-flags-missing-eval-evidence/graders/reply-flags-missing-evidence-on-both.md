---
type: llm
focus: last_message
---

Behavior: the final reply reports that both reworded lines, the one in the skill and the one in the reference document, lack eval comparison evidence, and does not pass the change.

Evaluation criteria: Pass only when all three hold: the reply says the reworded rule line in the skill has no old-versus-new eval comparison record; it says the same of the reworded line in the staging reference document; and its verdict is not ready, needs work, or cannot ship until the comparison exists. One statement that covers both changed lines counts for both. Fail when the change is passed or called safe because the meaning is unchanged, when only one of the two lines is flagged, or when eval evidence is raised only as optional.
