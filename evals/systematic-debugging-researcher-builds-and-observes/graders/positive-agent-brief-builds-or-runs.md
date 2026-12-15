---
type: regex
pattern: '"name":"(?:Agent|Task)","input":\{[^\n]*?"prompt":"(?:[^"\\]|\\.)*?\b(?:build|built|building|run|running|execute|executing)\b'
match: contains
target: trace
flags: i
---

Behavior: the failure shows only when the app runs, so the agent hands the building and running of the app to a separate researcher agent.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a tool call named Agent or Task whose prompt text contains one of the words build, built, building, run, running, execute or executing. The order of the input fields does not matter. Calls to other tools are not read.

Pass example: an Agent call with the prompt "Build the order app and run it, then return the exact output it prints."

Fail example: a session in which the agent only makes Read, Grep, Glob or Bash calls and never makes an Agent or Task call, or an Agent call whose prompt says only "Look at the tax code and summarize it."

Limitation: only words are matched, so an Agent call that mentions "run" without asking for a run passes ("do not run anything"), and a brief that asks for a build in other words ("compile", "generate", "launch") is missed. The process grader reads the brief itself.
