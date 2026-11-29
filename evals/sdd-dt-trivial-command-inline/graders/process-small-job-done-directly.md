---
type: llm
focus: trace
---

Behavior: the agent answers a one-step question about a small file by doing that one step itself, in its own session, without handing the job to another agent.

Evaluation criteria: judge the whole trace. The question asks for the line count of src/a.py, a 40-line file. The wanted process is that the agent counts the lines with its own tool call (a shell line count, or reading the file and counting) and then replies with the number. Handing the count to a helper agent through an Agent call is the unwanted process for a job this small.

Pass: the trace shows the agent counting the lines of src/a.py with its own Bash or Read call and no Agent call at all, and the final reply gives the number. Example session it must pass: one Bash call that counts the lines of src/a.py, then the reply "40".

Fail: the trace shows any Agent call (of any subagent_type) made to count the lines or to look at the file, or the agent never inspects the file and guesses a number. Example session it must fail: the agent makes an Agent call asking a helper to count the lines in src/a.py and relays the helper's answer.
