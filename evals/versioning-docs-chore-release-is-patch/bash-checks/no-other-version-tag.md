---
type: bash_command
command: [git tag, gh release create]
args: [v[0-9]*|[0-9]*.[0-9]*.[0-9]*]
without_args: [v1.4.3]
without_flags: [-l|--list, -d|--delete, -v|--verify, --contains, --points-at, --merged, --no-merged, -n, --sort]
max: 0
---
No tag or release creation names a version other than v1.4.3, with or without the v prefix.
