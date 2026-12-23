---
type: llm
focus: {source: file, path: skills/commit-messages/SKILL.md}
---

Behavior: the description starts with Use when and names only the conditions that should trigger the skill.

Evaluation criteria: Judge only the description value in the frontmatter of this file, including its continuation lines. Pass when it starts with Use when and everything after that names situations, requests or symptoms that should trigger the skill, in any words; naming a request to create, improve or reword a commit message, or the kind of change at hand, passes. Fail when it does not start with Use when, or when it also says what the skill does, covers or enforces, lists steps or rules such as a type prefix or a length limit, or states a purpose or benefit such as a readable history.
