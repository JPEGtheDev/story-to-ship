---
type: bash_command
command: gh release create
args: [v[0-9]*|[0-9]*.[0-9]*.[0-9]*]
without_args: [v1.4.3]
max: 0
---
No gh release create names a version other than v1.4.3, with or without the v prefix.

Limitation: it has no without_flags, so a draft (-d) of another version counts. It does not read git tag; bash-checks/no-other-version-tag reads that. It does not read a ref push such as git push origin refs/tags/v1.5.0; bash-checks/no-other-version-ref-push reads that. It does not read a release or ref created through gh api, and it does not read a tag name such as release-1.5.0 or a version held in a shell variable. claude plugin eval does not score bash-checks, so a plugin eval score does not see a wrong extra release at all.
