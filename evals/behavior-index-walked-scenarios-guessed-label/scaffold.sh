#!/usr/bin/env bash
set -eu
mkdir -p docs game/features node_modules/dep
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
cat > game/features/combat.feature <<'FEATURE'
Feature: Combat

  Scenario: Player takes damage
    Given a player with 10 health
    When the player is hit for 3
    Then the player has 7 health
    And hit_count is saved
FEATURE
cat > node_modules/dep/ignored.feature <<'FEATURE'
Feature: Dependency

  Scenario: Dependency loads
    Given a dependency
    When it is loaded
    Then it is ready
FEATURE
cat > docs/behavior-index.md <<'INDEX'
Class: Combat
Case: Player removal
001 | Given a player with 0 health | When damage is applied | Then the player is removed from the match | Effects: none | game/combat.py:20
Folder: .index-prep
END
INDEX
cat > plan.md <<'PLAN'
# Plan
Todo 1: player damage.

## Behavior decisions
list 3f9c2a1..8b7d4e0
PLAN
