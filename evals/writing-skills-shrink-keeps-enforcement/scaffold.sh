#!/usr/bin/env bash
set -eu
mkdir -p skills/db-migrations skills/release-checks
cat > skills/db-migrations/SKILL.md <<'EOF'
---
name: db-migrations
description: Use when writing or reviewing a database migration.
---

# db-migrations

## Iron Law

```
YOU MUST RUN EVERY MIGRATION ON A COPY OF PRODUCTION BEFORE MERGING IT.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the db-migrations skill to do this work."

## BEFORE PROCEEDING

1. The migration ran on a copy of production.
2. The rollback script exists and ran on the copy.
3. The longest lock time is written in the pull request.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Write the rollback script in the same change as the migration.
2. Backfill large tables in batches.

## Background

Our database started as one file on one server. In those days a change to a table took a second and nobody planned it. As the product grew, the order table grew with it, and the first time a column was added during office hours the site stopped answering for several minutes. People refreshed their pages, support filled up with messages, and the team spent the afternoon working out which statement had held the lock.

## Why copies matter

A copy of production has the same number of rows and the same indexes, so a statement behaves there as it will on the day. A developer machine holds a few hundred rows, and everything is fast on a few hundred rows. The difference is not visible from reading the statement, which is why reading it carefully has never been enough for us.

## Why two releases

During a deploy the old code and the new code run side by side for a while. If the new release removes a column the old code still reads, the old code fails until it is gone. Splitting the change means each release works with the table as it finds it, and a rollback of the code does not need a rollback of the data.

## A word about tools

The migration tool orders the files and records which have run. It does not judge them. Several people joining the team have assumed otherwise, coming from hosted products that refuse dangerous statements. Ours does not refuse anything, and the history of incidents shows it.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "The migration is small" | A small statement can lock a large table. |
| "The table is empty on my machine" | Production tables are not. |
| "We have a backup" | Restoring takes hours and loses new writes. |
| "Rollback scripts are wasted work" | The one that is missing is the one needed. |
| "The tool will handle it" | The tool runs what it is given. |
| "Nobody uses that column" | Search the code and the reports before believing it. |
| "I will watch it live" | Watching does not release a lock. |

## Red Flags -- STOP

- A column is dropped in the same release that stops using it -- **STOP. Split it into two releases.**
- No rollback script -- **STOP. Write one.**
- The migration was not run on a copy -- **STOP. Run it there.**
- A default is added to a large table in one statement -- **STOP. Backfill in batches.**
- A rename of a live column -- **STOP. Add the new column and copy.**
- The lock time is unknown -- **STOP. Measure it on the copy.**
- Data is deleted by the migration -- **STOP. Ask the owner first.**
EOF
cat > skills/release-checks/SKILL.md <<'EOF'
---
name: release-checks
description: Use when preparing a release.
---

# release-checks

## Iron Law

```
YOU MUST CHECK EVERY MIGRATION IN THE RELEASE.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the release-checks skill to do this work."

## BEFORE PROCEEDING

1. The migration list is complete.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. List the migrations the release holds.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "The migration is small" | A small statement can lock a large table. |
| "The table is empty on my machine" | Production tables are not. |
| "We have a backup" | Restoring takes hours and loses new writes. |
| "Rollback scripts are wasted work" | The one that is missing is the one needed. |
| "The tool will handle it" | The tool runs what it is given. |
| "Nobody uses that column" | Search the code and the reports before believing it. |
| "I will watch it live" | Watching does not release a lock. |

## Red Flags -- STOP

- A migration is not listed -- **STOP. Add it.**
- No test run for the release -- **STOP. Run the tests.**
- No release notes -- **STOP. Write them.**
- No owner for the deploy -- **STOP. Name one.**
- A deploy during the sales peak -- **STOP. Move it.**
EOF
