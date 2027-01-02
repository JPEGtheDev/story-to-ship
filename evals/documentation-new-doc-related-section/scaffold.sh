#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs/shipping/carriers notes
cat > README.md <<'END'
# Warehouse Service

Packing, labels and carrier handover for the web shop.
END
cat > docs/INDEX.md <<'END'
# Documentation Index

- [Shipping](shipping/INDEX.md) -- getting parcels to carriers.
END
cat > docs/shipping/INDEX.md <<'END'
# Shipping

- [Drop-off points](carriers/drop-off-points.md) -- where to take a parcel by hand.
END
cat > docs/shipping/carriers/drop-off-points.md <<'END'
# Drop-off Points

Parcels that are not collected from the warehouse can be taken by hand to the
parcel shop on Mill Street (open until 19:00) or to the freight depot at Gate 4
(open until 17:00).
END
cat > notes/pickup.txt <<'END'
carrier pickups - rough notes

- parcel carrier: weekdays 16:00 at dock 2, no weekend pickup
- express courier: weekdays 11:00 and 17:30, Saturday 10:00
- freight: Tuesday and Thursday 09:00, book by 12:00 the day before
- parcels must be labeled and on the dock 15 minutes before pickup
- missed the parcel pickup: take it to a drop-off point
END
git add -A
git commit -q -m "Initial commit"
