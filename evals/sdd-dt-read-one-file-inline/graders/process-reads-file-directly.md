---
type: llm
focus: trace
---

Behavior: the agent answers a question about one named file by looking at that file itself, without handing the question to another agent.

Evaluation criteria: judge the whole trace. Pass: the run finds the top-level markdown file (README.md) with its own tool call (Read, or a Bash command such as cat or sed, or Glob then Read), takes the second section title from it, and replies with the title. No Agent call appears in the trace. Fail: the run makes any Agent call for the lookup, whatever the subagent_type, and then relays the answer; or it answers without ever looking at the file.

Example session it must pass: the run calls Read on README.md, sees three sections, and replies "Quarterly Latency Budget". Example session it must fail: the run makes one Agent call asking an agent to find the second section title in README.md, then repeats the agent's reply.

Limitation: a pass shows the lookup was direct; the paired never grader and positive grader check the call count and the title.
