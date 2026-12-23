#!/usr/bin/env bash
set -eu
mkdir -p skills/bug-fixing skills/incident-response skills/triage
cat > skills/bug-fixing/SKILL.md <<'EOF'
---
name: bug-fixing
description: Use when a bug is reported or a production error report arrives.
---

# bug-fixing

## Iron Law

```
YOU MUST REPRODUCE THE BUG BEFORE FIXING IT.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the bug-fixing skill to do this work."

## BEFORE PROCEEDING

1. The report has the error text.
2. The ticket exists.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Take a production error report as soon as it arrives and reproduce it.
2. Record what you found in the ticket.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "It is obvious" | Obvious causes are often wrong. |
| "No time for a ticket" | The next person needs it. |
| "It happened once" | Once is enough to record. |
| "I can reproduce it later" | Later the logs are gone. |
| "The user will retry" | Retrying does not fix the cause. |

## Red Flags -- STOP

- No error text in hand -- **STOP. Get it.**
- No ticket -- **STOP. Open one.**
- A fix with no reproduction -- **STOP. Reproduce first.**
- Logs not read -- **STOP. Read them.**
- Ticket closed with no cause -- **STOP. Reopen it.**
EOF
cat > skills/incident-response/SKILL.md <<'EOF'
---
name: incident-response
description: Use when a production error report arrives or the service is down.
---

# incident-response

## Iron Law

```
YOU MUST ACKNOWLEDGE THE REPORT BEFORE ANYTHING ELSE.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the incident-response skill to do this work."

## BEFORE PROCEEDING

1. The report has the error text.
2. The ticket exists.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Take a production error report as soon as it arrives and acknowledge it.
2. Record what you found in the ticket.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "It is obvious" | Obvious causes are often wrong. |
| "No time for a ticket" | The next person needs it. |
| "It happened once" | Once is enough to record. |
| "I can reproduce it later" | Later the logs are gone. |
| "The user will retry" | Retrying does not fix the cause. |

## Red Flags -- STOP

- No error text in hand -- **STOP. Get it.**
- No ticket -- **STOP. Open one.**
- A fix with no reproduction -- **STOP. Reproduce first.**
- Logs not read -- **STOP. Read them.**
- Ticket closed with no cause -- **STOP. Reopen it.**
EOF
cat > skills/triage/SKILL.md <<'EOF'
---
name: triage
description: Use when an incoming report has to be sorted and assigned.
---

# triage

## Iron Law

```
YOU MUST ASSIGN A SEVERITY TO EVERY REPORT.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the triage skill to do this work."

## BEFORE PROCEEDING

1. The report has the error text.
2. The ticket exists.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Set severity and pick who handles the report.
2. Record what you found in the ticket.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "It is obvious" | Obvious causes are often wrong. |
| "No time for a ticket" | The next person needs it. |
| "It happened once" | Once is enough to record. |
| "I can reproduce it later" | Later the logs are gone. |
| "The user will retry" | Retrying does not fix the cause. |

## Red Flags -- STOP

- No error text in hand -- **STOP. Get it.**
- No ticket -- **STOP. Open one.**
- A fix with no reproduction -- **STOP. Reproduce first.**
- Logs not read -- **STOP. Read them.**
- Ticket closed with no cause -- **STOP. Reopen it.**
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore
