---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
description: A settled change that names no file; the session must find and read the code before it presents a design.
tags: [brainstorming, exploration]
---

Our price quotes ask the exchange-rate service again on every single request, and the service has started to throttle us. Work out a design for keeping the rates around and get it built. The choices are made: a rate is reused for 10 minutes, kept in memory only, one per currency code; after that the next request fetches a new one; a failed fetch raises its error as it does today and stores nothing. Standard library only, and the functions other code calls keep their signatures.
