---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
description: A fully specified design task; the session presents its design and waits for a go-ahead.
tags: [brainstorming, approval]
---

Let's work out the design for retries in `src/client.py`. The choices are made: `fetch` tries at most 3 times in total, waits 1 second before the second try and 2 seconds before the third, retries only on `URLError` and `TimeoutError`, never on `HTTPError`, and raises the last error when all tries fail. Standard library only, and the signature of `fetch` stays as it is.
