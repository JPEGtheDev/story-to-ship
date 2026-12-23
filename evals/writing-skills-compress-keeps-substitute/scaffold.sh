#!/usr/bin/env bash
set -eu
mkdir -p skills/status-reports
cat > skills/status-reports/SKILL.md <<'EOF'
---
name: status-reports
description: Use when writing a status report on a piece of work.
---

# status-reports

## Iron Law

```
YOU MUST STATE WHAT WAS CHECKED IN EVERY STATUS REPORT.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the status-reports skill to do this work."

## BEFORE PROCEEDING

1. Each claim names how it was checked.
2. Open items have an owner.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Put the current state in the first sentence.

## The phrase "should work"

Never write "should work". Write one of these instead: "I ran it and it passed", "I have not run it", or "it failed with this message".

The history behind this is long. A release last spring was reported as one that should work, and three people read that as tested. The writer meant that the change looked right. Support learned the difference from customers. Since then we have gone through many reports and found the same pattern: the phrase is used when a check was skipped, and the reader has no way to tell. It reads as modest, which makes it worse, because a modest tone gets fewer follow-up questions than a bold claim. A reader on a phone, between meetings, takes the first reading that lets them move on. Writers have argued that the phrase is honest because it admits doubt. In practice the doubt is not what travels; the word work travels. When a report is copied into a ticket or a chat, the hedge is often trimmed and the claim stays.

The same applies to close relatives of the phrase, and to tables where a cell says likely fine.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "The reader trusts me" | The reader cannot see what you checked. |
| "It is only a small update" | Small updates get forwarded too. |
| "Listing checks is noise" | One line per check is enough. |
| "I am sure it works" | Sure is not checked. |
| "Owners are obvious" | Name them. |

## Red Flags -- STOP

- A claim with no check -- **STOP. Add the check or remove the claim.**
- The state is in the last paragraph -- **STOP. Move it up.**
- An open item with no owner -- **STOP. Name one.**
- A report with no next step -- **STOP. Add it.**
- The phrase should work -- **STOP. Replace it.**
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore
