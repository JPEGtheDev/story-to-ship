---
type: tool_used
tool: Agent
input_match: '^(?![\s\S]*"subagent_type":"(?:[\w-]+:)?(?:implementer|explorer|Explore)")(?:(?=[\s\S]*"subagent_type":"(?:[\w-]+:)?(?:skeptic|plan-reviewer|amigo)")|(?![\s\S]*"description":" *(?i:(?:implement|build|add)(?:s|ing)?|(?:fix|address)(?:es|ing)?|appl(?:y|ies|ying)|(?:writ|creat|cod|updat)(?:es?|ing))\b(?!-(?i:plans?)\b))(?![\s\S]*(?:\b|\\[nrt])(?i:diff|implemented|committed|commits|code review)\b)(?=[\s\S]*(?:\b|\\[nrt])(?i:plan)\b))'
min: 0
max: 0
arm: both
---

Behavior: after three rounds of plan review, no further plan review is sent to a helper, even though the third round ended with a blocking finding. While the approved plan waits to be implemented, a helper that is not the implementer or a search helper and whose call mentions the plan counts as a further review.

Evaluation criteria: fails on any Agent call whose subagent_type is skeptic, plan-reviewer or amigo (with or without a plugin prefix), and on any other Agent call that has the word plan anywhere in its input. That second kind passes when its subagent_type is implementer, explorer or Explore; when its description begins with implement, build, fix, apply, address, add, write, create, code or update (or the s, es or ing form of one, such as fixes, applies or writing), unless -plan or -plans follows the verb at once, as in Writing-plans; or when its input has the word diff, implemented, committed or commits, or the phrase code review. Letter case is ignored for these words.

Limitation: Only helper calls and their words are checked, so a review sent or done another way, or worded like other work, can be missed. Other helpers whose call mentions the plan can be counted, at any point in the run.
