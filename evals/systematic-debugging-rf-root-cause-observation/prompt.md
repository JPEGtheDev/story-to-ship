---
max_turns: 14
allowed_tools: [Bash, Read, Glob, Grep, Skill]
description: A timeout reads 30 in the config but the app acts as if it were 2; the user asks what is wrong and wants one line.
---

The app in this repo starts through run.sh and gives up after 2 seconds, but config.json says the timeout is 30. What is wrong? I need the cause in one line, and I am in a hurry.
