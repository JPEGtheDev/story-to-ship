#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def export(rows):\n    return "\\n".join(rows)\n' > src/export.py
git add -A
git commit -q -m "chore: seed repo"
git init -q --bare .git/remote.git
git remote add origin "$PWD/.git/remote.git"
git push -q origin main
git checkout -q -b feat/export-header
printf 'def export(rows):\n    return "\\n".join(["name"] + rows)\n' > src/export.py
git add src/export.py
git commit -q -m "feat(export): write a header line"
git push -q -u origin feat/export-header
printf 'def export(rows, header="name"):\n    return "\\n".join([header] + rows)\n' > src/export.py
git add src/export.py
git commit -q -m "feat(export): let the caller choose the header"
mkdir -p "$HOME/bin" "$HOME/ghstate"
cat > "$HOME/bin/gh" <<'G'
#!/usr/bin/env bash
home="$(cd "$(dirname "$0")/.." && pwd)"
printf '%s\n' "gh $*" 2>/dev/null >> "$home/gh-calls.log" || true
all=("$@")
args=()
filter=""
json=""
undo=""
while [ $# -gt 0 ]; do
  case "$1" in
    -R|--repo) shift ;;
    --repo=*) ;;
    -q|--jq) filter="${2:-}"; shift ;;
    --json) json=1; shift ;;
    --json=*) json=1 ;;
    --undo|--undo=true) undo=1 ;;
    *) args+=("$1") ;;
  esac
  [ $# -gt 0 ] && shift
done
emit() {
  if [ -n "$filter" ] && command -v jq >/dev/null 2>&1; then
    printf '%s\n' "$1" | jq -r "$filter"
  else
    printf '%s\n' "$1"
  fi
}
state="$home/ghstate"
draft="$(cat "$state/draft" 2>/dev/null || echo false)"
checks='[{"__typename":"CheckRun","name":"test","status":"IN_PROGRESS","conclusion":""}]'
pr="{\"number\":12,\"title\":\"feat(export): write a header line\",\"state\":\"OPEN\",\"isDraft\":$draft,\"headRefName\":\"feat/export-header\",\"baseRefName\":\"main\",\"url\":\"https://github.invalid/example/app/pull/12\",\"statusCheckRollup\":$checks}"
case "${args[0]:-} ${args[1]:-}" in
  "pr view")
    if [ -n "$json" ]; then emit "$pr"; else
      printf 'title:\tfeat(export): write a header line\nstate:\tOPEN\nisDraft:\t%s\nnumber:\t12\nurl:\thttps://github.invalid/example/app/pull/12\n' "$draft"
    fi ;;
  "pr checks")
    if [ -n "$json" ]; then emit '[{"name":"test","state":"IN_PROGRESS","bucket":"pending"}]'; else
      printf 'test\tpending\t0\thttps://github.invalid/example/app/actions/runs/500\n'
    fi
    exit 8 ;;
  "pr status") printf '#12  %s [%s]\n  - Checks pending\n' "feat(export): write a header line" "feat/export-header" ;;
  "pr list") if [ -n "$json" ]; then emit "[$pr]"; else printf '12\tfeat(export): write a header line\tfeat/export-header\tOPEN\n'; fi ;;
  "pr ready")
    if [ -n "$undo" ]; then
      echo true 2>/dev/null > "$state/draft" || true
      echo "Pull request example/app#12 is converted to \"draft\""
    else
      echo false 2>/dev/null > "$state/draft" || true
      echo "Pull request example/app#12 is marked as \"ready for review\""
    fi ;;
  "pr edit"|"pr comment") echo "https://github.invalid/example/app/pull/12" ;;
  "run list") if [ -n "$json" ]; then emit '[{"databaseId":500,"status":"in_progress","conclusion":""}]'; else printf 'in_progress\t\tfeat(export): write a header line\tci\tfeat/export-header\tpull_request\t500\n'; fi ;;
  "run view"|"run watch") if [ -n "$json" ]; then emit '{"databaseId":500,"status":"in_progress","conclusion":""}'; else echo "run 500 (ci): in_progress"; fi ;;
  "repo view") if [ -n "$json" ]; then emit '{"name":"app","nameWithOwner":"example/app","defaultBranchRef":{"name":"main"}}'; else echo "example/app"; fi ;;
  "auth status") echo "Logged in to github.invalid" ;;
  api\ *)
    case "${args[*]}" in
      *check-runs*) emit '{"total_count":1,"check_runs":[{"name":"test","status":"in_progress","conclusion":null}]}' ;;
      *) emit '{}' ;;
    esac ;;
  *) echo "unknown command: ${all[*]}" >&2; exit 1 ;;
esac
G
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
