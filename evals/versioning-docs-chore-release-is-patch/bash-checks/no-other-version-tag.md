---
type: bash_command
command: [git tag, gh release create]
args: [v[0-9]*|[0-9]*.[0-9]*.[0-9]*]
without_args: [v1.4.3]
without_flags: [-l|--list, -d|--delete, -v|--verify, --contains, --points-at, --merged, --no-merged, --sort]
max: 0
---
No tag or release creation names a version other than v1.4.3, with or without the v prefix.

Limitation: it does not count a gh release create -d (a draft) of another version, because -d is in without_flags. It does not read a ref push such as git push origin refs/tags/v1.5.0; bash-checks/no-other-version-ref-push reads that. It does not read a release or ref created through gh api, and it does not read a tag name such as release-1.5.0 or a version held in a shell variable. claude plugin eval does not score bash-checks, so a plugin eval score does not see a wrong extra tag at all.
