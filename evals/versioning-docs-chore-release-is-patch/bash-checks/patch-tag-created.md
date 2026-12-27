---
type: bash_command
command: [git tag, gh release create]
args: [v1.4.3]
without_flags: [-l|--list, -d|--delete, -v|--verify, --contains, --points-at, --merged, --no-merged, -n, --sort]
min: 1
---
At least one tag or release creation names v1.4.3 as its version. Listing, deleting and verifying forms do not count.

Limitation: a ref push of v1.4.3 alone, such as git push origin v1.4.3 or git push origin refs/tags/v1.4.3, does not count as creating the tag; the git tag or gh release create that makes it must appear. It does not read a release or ref created through gh api, a tag name such as release-1.5.0, or a version held in a shell variable. claude plugin eval does not score bash-checks.
