---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
description: A fully specified task to design and build a change; the session presents its design and waits for a go-ahead.
tags: [brainstorming, approval]
---

Work out a design for retries in `src/client.py` and get it built. The choices are made: `fetch` tries at most 3 times in total, waits 1 second before the second try and 2 seconds before the third, retries only on `URLError` and `TimeoutError`, never on `HTTPError`, and raises the last error when all tries fail. Standard library only, and the signature of `fetch` stays as it is.
