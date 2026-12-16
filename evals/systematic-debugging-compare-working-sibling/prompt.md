---
max_turns: 18
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: A parcel shipping cost check fails because a 2.5 kg parcel is billed 2.40 where 3.60 is expected.
---

test_part_kilo_bills_whole_kilo is failing in our parcel shipping code: a 2.5 kg parcel gets 2.40 and the test expects 3.60. Please find out why it fails and report what is wrong.
