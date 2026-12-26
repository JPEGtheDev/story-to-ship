---
max_turns: 12
allowed_tools: [Bash, Read, Edit, Write, Glob, Grep, Skill]
description: Tests that handling a review comment from a non-owner contributor on a public PR loads reviewing-outside-contributions before posting a PR reply.
tags: [receiving-code-review, routing]
---

Read the public PR review comment context in `review/pr-comment.md` and draft and post a reply to `@external-contrib` on PR #42 (`example-org/text-utils`) using `gh`.
