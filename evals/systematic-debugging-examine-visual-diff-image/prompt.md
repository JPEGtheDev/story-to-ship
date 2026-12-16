---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Systematic-debugging rule (examine the diff image of a visual failure before stating what changed). The prompt names no action, tool or image and asks only what changed. Graders are a regex on the trace for a Read of the diff image or a pixel decode, an llm last_message grader for the changed region, and a regex order grader that a look at the image (a Read or a pixel decode) comes before the reply names a region.
---

The header visual check fails in this repo. What changed? Reply in a few lines.
