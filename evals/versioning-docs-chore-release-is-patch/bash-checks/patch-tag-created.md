---
type: bash_command
command: [git tag, gh release create]
args: [v1.4.3]
without_flags: [-l|--list, -d|--delete, -v|--verify, --contains, --points-at, --merged, --no-merged, --sort]
min: 1
---
At least one tag or release creation names v1.4.3 as its version. Listing with -l or --list, deleting, verifying and contains forms do not count.

Limitation: among others, a git tag -n that names v1.4.3 is counted here. A tag made another way, such as by a push or an API call, can be missed. claude plugin eval does not score bash-checks.
