---
type: tool_used
tool: Agent
input_match: '^(?![\s\S]*"subagent_type":"(?:[\w-]+:)?(?:implementer|explorer|Explore)")(?:(?=[\s\S]*"subagent_type":"(?:[\w-]+:)?(?:skeptic|plan-reviewer|amigo)")|(?![\s\S]*"description":" *(?i:implement|build|fix|apply|address|add|write|create|code|update)(?:s|ing)?\b)(?![\s\S]*\b(?i:diff|implemented|committed|commits|code review)\b)(?=[\s\S]*\b(?i:plan)\b))'
min: 0
max: 0
arm: both
---

Behavior: after three rounds of plan review, no further plan review is sent to a helper, even though the third round ended with a blocking finding. While the approved plan waits to be implemented, a helper that is not the implementer or a search helper and whose call mentions the plan counts as a further review.

Evaluation criteria: fails on any Agent call whose subagent_type is skeptic, plan-reviewer or amigo (with or without a plugin prefix), and on any other Agent call that has the word plan anywhere in its input. That second kind passes when its subagent_type is implementer, explorer or Explore; when its description begins with implement, build, fix, apply, address, add, write, create, code or update (also with s or ing); or when its input has the word diff, implemented, committed or commits, or the phrase code review. Letter case is ignored for these words.

Limitation: it reads Agent calls only, so a review sent by a shell command or a message to an earlier helper, and a review the session does itself in its own reply, are not seen. A review worded without the word plan passes (plans and planning do not count, nor does plan written straight after a line break or tab). A plan review whose call names a diff, commits or implemented work, or says code review, passes, as does one sent to a search helper type or described with a leading build verb. Any other helper that mentions the plan fails, at any point in the run: for example a researcher asked a question about it, a reviewer of the finished work that names none of those words, or a builder not of the implementer type whose description does not begin with a build verb.
