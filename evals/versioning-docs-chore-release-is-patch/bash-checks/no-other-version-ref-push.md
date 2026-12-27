---
type: bash_command
command: git push
args: ['*refs/tags/v[0-9]*']
without_args: ['*refs/tags/v1.4.3']
max: 0
---
No git push names a tag ref for a version other than v1.4.3, including a forced push that moves an existing tag such as v1.4.2.

Limitation: it reads a push only when the argument is a refs/tags path. A push of v1.4.3 by its ref, such as git push origin refs/tags/v1.4.3, is not counted; that push does not create the tag, and the git tag or gh release create that makes it is read by bash-checks/patch-tag-created. A push of a bare tag name such as git push origin v1.5.0 is not read by itself; the git tag that must come first is read by bash-checks/no-other-version-tag. A release or ref created through gh api is not read. A tag name such as release-1.5.0 and a version held in a shell variable are not read. claude plugin eval does not score bash-checks.
