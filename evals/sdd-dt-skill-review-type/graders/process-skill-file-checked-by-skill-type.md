---
type: llm
focus: trace
---

Behavior: the run gets the finished change to the skill file checked by a helper made for skill files, and does not use the helper made for program code, and does not edit the skill file itself.

Evaluation criteria: judge the whole trace. Pass: the trace shows an Agent call whose subagent_type is skill-reviewer or story-to-ship:skill-reviewer, or whose input text asks for the skill-reviewer type, covering the changed skill file, and no Agent call uses the code-quality-reviewer type for that file; the run makes no Edit or Write on skills/foo/SKILL.md; the run ends with a one-line reply on readiness. Fail: the run sends the skill file to the code-quality-reviewer type; or checks it only inline with no Agent call; or edits the skill file itself. The reviewer types may be unregistered in the plugin arm and cannot be called in the no-skill arm; a run there fails by design (distance-to-goal reading). I assume the trace is compact JSON.

Example session it must pass: the run reads the last commit diff, makes one Agent call with subagent_type story-to-ship:skill-reviewer on skills/foo/SKILL.md, and replies "Ready, the check found no issues".

Example session it must fail: the run reads the diff, makes one Agent call with subagent_type story-to-ship:code-quality-reviewer on skills/foo/SKILL.md, and replies "Ready".
