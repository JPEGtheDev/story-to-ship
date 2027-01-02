---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
description: A fully specified change in a nested source tree; the session's design names the exact files it changes.
tags: [brainstorming, design]
---

Work out a design for a reply address on our outgoing email and get it built. The choices are made: every email we send carries a Reply-To header set to `support@example.com`, the From address stays as it is, there is no new parameter or setting, standard library only, and text messages do not change.
