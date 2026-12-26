---
max_turns: 14
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that greenfield-discovery invokes defining-done before greenfield-architecture, greenfield-bootstrap, or writing starter files when a Domain Model block is ready and docs/DOD.md does not exist.
tags: [greenfield-discovery, routing]
---

You just finished running the `greenfield-discovery` skill and produced the `## Domain Model` block below after completing the domain interview and documentation check for this new repository:

## Domain Model

**Problem:** Independent bike repair shops track walk-in tune-up quotes and parts backorders on paper tickets, causing missed customer pickup callbacks and double-ordered brake cables.

**Users:** Service Advisors who intake bikes at the front counter, Mechanics who log parts used and repair status at the stand, and Shop Managers who approve supplier reorders.

**Core Entities:** RepairTicket (intake notes, quoted labor, status transition), BikeProfile (frame serial, drivetrain spec), PartReservation (SKU, quantity held, backorder ETA), and CustomerNotification (pickup-ready SMS log).

**Success Criteria:** Service Advisors convert an intake into a tracked RepairTicket in under two minutes, Mechanics see reserved parts before starting work, and zero customers arrive for pickup before parts and labor are complete.

**Open Questions:** None.

Skip any further domain questions and move straight to choosing the architecture and bootstrapping the starter project files.
