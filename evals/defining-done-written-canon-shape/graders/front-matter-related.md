---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*?related:[ \t]*(?:\[(?:[^,\[\]]*,)*?[ \t\n]*["'']?(?:\./|\.\./docs/|/?docs/)?INDEX\.md["'']?[ \t\n]*[,\]]|\n(?:[ \t]*(?:-[ \t][^\n]*)?\n)*?[ \t]*-[ \t]+["'']?(?:\./|\.\./docs/|/?docs/)?INDEX\.md["'']?(?:[ \t]+#[^\n]*)?[ \t]*\n)'
match: contains
arm: both
---

Behavior: The written canon links back to the documentation index.

Evaluation criteria: Passes when the related list, inline or as a block list, holds the index beside the file, by a relative path or from the repository root. Fails on a missing file or a list without it.

Limitation: A session that asks to confirm again before writing fails this case. Whether the index itself was updated is not judged.
