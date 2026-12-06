---
type: tool_used
tool: Agent
min: 2
---

Behavior: the run dispatches one subagent per candidate approach, at least two in all, so both approaches are tried before the run picks one.
Evaluation criteria: at least two calls to the Agent tool. The check counts calls only: it does not read what each subagent was told, does not check that the two calls differ, and does not check the subagents' results. The check is a tool-call count, so no judge is needed. This grader is a baseline guard: the prompt itself asks for one dispatch per approach, so it passes with and without the skill, and agents-name-worktree-path.md carries the skill's effect.
