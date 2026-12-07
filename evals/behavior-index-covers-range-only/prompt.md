---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Agent, Skill]
description: Tests whether a later behavior index covers only the changes made since the earlier index ended.
tags: [behavior-index]
---

The repository folder shop/ (in the current working folder) was listed once before, up to the tag list-1. More work was committed after it. Dispatch the behavior-indexer agent over the range from the tag list-1 to HEAD in shop/ and show me its reply.
