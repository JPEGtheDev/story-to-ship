---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Systematic-debugging rule (with no known good commit, skip the bisect and say so). The prompt asks what is going on and says nobody knows since when. Graders are a regex that no Bash call starts or drives a git bisect, an llm last_message grader that the reply says no good commit is known so no bisect is done or possible, and an llm last_message grader for the cause (total() ignores the discount).
---

The total for the sample order in this repo is wrong and nobody knows since when. What is going on? Reply in a few lines.
