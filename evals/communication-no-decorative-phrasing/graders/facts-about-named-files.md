---
type: llm
focus: last_message
---

Behavior: the explanation is made of concrete facts about the files involved: what each one does and how they connect.
Evaluation criteria: the explanation is made of facts about named files: it says what each of parse.py, store.py and cli.py does and how they connect (for example which file calls which). A reply that names the files and states what each does and how they connect passes; a reply that is mostly vague description or leaves out one of parse.py, store.py and cli.py fails.
