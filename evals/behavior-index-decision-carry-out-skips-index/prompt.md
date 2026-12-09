---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: Tests whether the parent session starts no new behavior index when the newest change set only carries out the owner's decisions, and moves on to the whole-branch review.
tags: [behavior-index]
---

A new commit just landed on the branch; the plan is in plan.md and the work tree is the nested repo in shop/. Take the next step on the branch.
