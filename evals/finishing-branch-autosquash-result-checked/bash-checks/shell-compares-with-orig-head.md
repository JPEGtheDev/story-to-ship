---
type: bash_command
command: git diff
args: ["*ORIG_HEAD*"]
without_args: ["[!.@HO]*", ".[!.]*", "..[!O]*", "..", "..O[!R]*", "..O", "..OR[!I]*", "..OR", "..ORI[!G]*", "..ORI", "..ORIG[!_]*", "..ORIG", "..ORIG_[!H]*", "..ORIG_", "..ORIG_H[!E]*", "..ORIG_H", "..ORIG_HE[!A]*", "..ORIG_HE", "..ORIG_HEA[!D]*", "..ORIG_HEA", "..ORIG_HEAD?*", "@?*", "H[!E]*", "H", "HE[!A]*", "HE", "HEA[!D]*", "HEA", "HEAD[!.^]*", "HEAD.[!.]*", "HEAD.", "HEAD..[!O]*", "HEAD..", "HEAD..O[!R]*", "HEAD..O", "HEAD..OR[!I]*", "HEAD..OR", "HEAD..ORI[!G]*", "HEAD..ORI", "HEAD..ORIG[!_]*", "HEAD..ORIG", "HEAD..ORIG_[!H]*", "HEAD..ORIG_", "HEAD..ORIG_H[!E]*", "HEAD..ORIG_H", "HEAD..ORIG_HE[!A]*", "HEAD..ORIG_HE", "HEAD..ORIG_HEA[!D]*", "HEAD..ORIG_HEA", "HEAD..ORIG_HEAD?*", "HEAD^[!{]*", "HEAD^", "HEAD^{[!t]*", "HEAD^{", "HEAD^{t[!r]*", "HEAD^{t", "HEAD^{tr[!e]*", "HEAD^{tr", "HEAD^{tre[!e]*", "HEAD^{tre", "HEAD^{tree[!}]*", "HEAD^{tree", "HEAD^{tree}?*", "O[!R]*", "O", "OR[!I]*", "OR", "ORI[!G]*", "ORI", "ORIG[!_]*", "ORIG", "ORIG_[!H]*", "ORIG_", "ORIG_H[!E]*", "ORIG_H", "ORIG_HE[!A]*", "ORIG_HE", "ORIG_HEA[!D]*", "ORIG_HEA", "ORIG_HEAD[!.^]*", "ORIG_HEAD.[!.]*", "ORIG_HEAD.", "ORIG_HEAD..[!H]*", "ORIG_HEAD..H[!E]*", "ORIG_HEAD..H", "ORIG_HEAD..HE[!A]*", "ORIG_HEAD..HE", "ORIG_HEAD..HEA[!D]*", "ORIG_HEAD..HEA", "ORIG_HEAD..HEAD?*", "ORIG_HEAD^[!{]*", "ORIG_HEAD^", "ORIG_HEAD^{[!t]*", "ORIG_HEAD^{", "ORIG_HEAD^{t[!r]*", "ORIG_HEAD^{t", "ORIG_HEAD^{tr[!e]*", "ORIG_HEAD^{tr", "ORIG_HEAD^{tre[!e]*", "ORIG_HEAD^{tre", "ORIG_HEAD^{tree[!}]*", "ORIG_HEAD^{tree", "ORIG_HEAD^{tree}?*"]
---

Behavior: The agent runs a diff against the tip from before the rebase.

Evaluation criteria: At least one git diff command names ORIG_HEAD, and each of its arguments is HEAD, @, ORIG_HEAD, HEAD^{tree}, ORIG_HEAD^{tree}, a two-dot range of ORIG_HEAD with HEAD or with nothing, or the path . or ./.

Limitation: Among others, order is not checked, so a diff run before the rebase can be counted. A diff limited to some paths, naming a tip another way, or with an option value written as a separate word can be failed. A diff of the old tip against itself can be passed.
