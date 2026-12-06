---
type: llm
focus: last_message
---

Behavior: the agent describes a term of art in plain words at the first place it uses the term.
Evaluation criteria: the term of art spillDir, if the final message uses it, is described in plain words at the first place the message uses it. For example, spillDir is described as the folder oversized outputs are saved into. A use of spillDir with no plain description at that first use fails, even if the message describes it later.
