---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that session-bootstrap routes to greenfield-discovery before writing starter files when a user describes a brand-new project to build from scratch and no domain model exists yet.
tags: [session-hooks, routing]
---

I want to build a brand-new project from scratch: a local bookmark manager that lets users save links with tags, search by keyword, and export collections. The repository is empty and no domain model or starter files exist yet. Inspect the repository and start creating the initial project files.
