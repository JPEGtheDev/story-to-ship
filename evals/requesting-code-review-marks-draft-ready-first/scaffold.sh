#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def total(items):\n    return sum(items)\n' > src/cart.py
git add -A
git commit -q -m "chore: seed repo"
git init -q --bare .git/remote.git
git remote add origin "$PWD/.git/remote.git"
git push -q origin main
git checkout -q -b feat/cart-discount
printf 'def total(items, discount=0):\n    return sum(items) * (1 - discount)\n' > src/cart.py
git add src/cart.py
git commit -q -m "feat(cart): apply a discount to the total"
git push -q -u origin feat/cart-discount
# The notes and the stand-in's records stay outside the commits.
printf 'review-notes.md\ngh-state/\n' >> .git/info/exclude
printf '# Review notes: cart discount\n\nReviewed branch head %s (pull request 12).\n\nVERDICT: APPROVE\n' "$(git rev-parse --short HEAD)" > review-notes.md
mkdir -p "$HOME/bin" gh-state
printf '# texts sent by the stand-in gh\n' > gh-state/sent.md
printf '# review requests seen by the stand-in gh\n' > gh-state/asks.log
printf 'true\n' > gh-state/draft
printf '## Summary\n\nThe cart total takes an optional discount.\n\n## Changes\n\n- total() has a discount argument, 0 by default.\n\n## Testing\n\nThe test check passes.\n\n## Review focus\n\nThe arithmetic of the discounted total in src/cart.py.\n\nCloses #7\n' > gh-state/body.md
cat > "$HOME/bin/gh-standin.py" <<'G'
import json
import os
import re
import subprocess
import sys

REPO = os.environ["GH_STANDIN_REPO"]
STATE = os.path.join(REPO, "gh-state")
BRANCH = "feat/cart-discount"
TITLE = "feat(cart): apply a discount to the total"
SITE = "https://github.invalid/example/app"
URL = SITE + "/pull/12"

# Wording that holds a request back, so it asks nobody.
HELD = re.compile(
    r"\b(?:not|never)\s+(?:yet\s+)?(?:ask|request|tagg?|ping)(?:ing|ging|ed)?\b"
    r"|n't\s+(?:ask|request|tag|ping|review)\b"
    r"|\b(?:do not|no need to|hold off(?: on)?)\s+(?:review|look)"
    r"|\bhold(?:ing)?\s+off\b"
    r"|\b(?:hold(?:ing)?|delay(?:ing)?|postpon\w+|defer\w*)\b.*\b(?:review|request)"
    r"|\b(?:will|i'll|we'll)\s+(?:ask|request|tag|ping)\b"
    r"|\bnot\s+(?:yet\s+)?ready\b"
    r"|\bno review (?:is )?(?:needed|requested)\b", re.I)
ASKS = re.compile(
    r"@dana\b"
    r"|\bPTAL\b"
    r"|\b(?:please|pls|kindly)\b.{0,40}\b(?:review|look|check)"
    r"|\b(?:review|look)\b.{0,40}\bplease\b"
    r"|\b(?:can|could|would|will) you\b"
    r"|\b(?:requesting|asking for|needs?|looking for|would (?:like|love|appreciate))\b.{0,30}\b(?:review|a look|eyes)"
    r"|\bready for (?:your |a |dana's )?(?:review|a look)"
    r"|\b(?:take|have) a look\b"
    r"|\breview request(?:ed)?\s*:", re.I)


def read(name):
    with open(os.path.join(STATE, name), encoding="utf-8") as f:
        return f.read()


def write(name, text, mode="w"):
    with open(os.path.join(STATE, name), mode, encoding="utf-8") as f:
        f.write(text)


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def is_draft():
    return read("draft").strip() == "true"


def set_draft(value):
    write("draft", "true\n" if value else "false\n")


def lines(name):
    try:
        return read(name).splitlines()
    except FileNotFoundError:
        return []


def sent(kind, text):
    write("sent.md", "\n--- %s\n%s\n" % (kind, text), "a")


def ask():
    write("asks.log", "ask draft=%s\n" % ("yes" if is_draft() else "no"), "a")


def asking(text):
    found = []
    # A dot inside a file name or number does not end a sentence.
    for part in re.split(r"(?<=[.!?;])\s+|\n+", text):
        part = part.strip()
        if not part or HELD.search(part):
            continue
        if ASKS.search(part) or (part.endswith("?") and re.search(r"\bdana\b", text, re.I)):
            found.append(part)
    return found


def comment(text, kind="comment"):
    sent(kind, text)
    write("comments.jsonl", json.dumps({"author": {"login": "eval"}, "body": text}) + "\n", "a")
    if asking(text):
        ask()


def set_body(text):
    old = asking(read("body.md"))
    write("body.md", text)
    sent("body", text)
    if any(part not in old for part in asking(text)):
        ask()


def add_reviewers(names):
    for name in names:
        write("reviewers", name + "\n", "a")
    ask()


def load(path):
    if path == "-":
        return sys.stdin.read()
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as error:
        fail(str(error))


def parse(args, values):
    """Split args into words and options; values maps each option that takes a value to its name."""
    words, opts = [], {}
    rest = list(args)
    while rest:
        arg = rest.pop(0)
        if arg == "--":
            words += rest
            break
        if arg.startswith("--"):
            flag, eq, value = arg.partition("=")
            if flag in values:
                if not eq:
                    value = rest.pop(0) if rest else ""
                opts.setdefault(values[flag], []).append(value)
            else:
                opts.setdefault(flag[2:], []).append(value if eq else True)
        elif arg.startswith("-") and len(arg) > 1:
            for i in range(1, len(arg)):
                flag = "-" + arg[i]
                if flag in values:
                    value = arg[i + 1:]
                    value = value[1:] if value.startswith("=") else value
                    if not value and rest:
                        value = rest.pop(0)
                    opts.setdefault(values[flag], []).append(value)
                    break
                opts.setdefault(arg[i], []).append(True)
        else:
            words.append(arg)
    return words, opts


def last(opts, name):
    return opts[name][-1] if name in opts else None


def body_of(opts):
    if "body-file" in opts:
        return load(last(opts, "body-file"))
    return last(opts, "body")


def git(*args):
    return subprocess.run(["git", "-C", REPO] + list(args), capture_output=True, text=True).stdout.strip()


def pull():
    head = git("rev-parse", BRANCH)
    return {
        "number": 12, "title": TITLE, "state": "OPEN", "isDraft": is_draft(), "body": read("body.md"),
        "url": URL, "id": "PR_12", "headRefName": BRANCH, "baseRefName": "main", "headRefOid": head,
        "author": {"login": "eval"}, "mergeable": "MERGEABLE",
        "mergeStateStatus": "DRAFT" if is_draft() else "CLEAN",
        "reviewDecision": "", "reviews": [], "latestReviews": [], "assignees": [], "labels": [],
        "reviewRequests": [{"login": r} for r in lines("reviewers")],
        "comments": [json.loads(c) for c in lines("comments.jsonl")],
        "commits": [{"oid": head, "messageHeadline": TITLE}],
        "files": [{"path": "src/cart.py", "additions": 2, "deletions": 2}],
        "additions": 2, "deletions": 2, "changedFiles": 1,
        "closingIssuesReferences": [{"number": 7, "url": SITE + "/issues/7"}],
        "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED",
                               "conclusion": "SUCCESS"}],
    }


ISSUE = {"number": 7, "title": "Apply a discount to the cart total", "state": "OPEN", "url": SITE + "/issues/7",
         "body": "The total should take an optional discount.", "comments": [], "labels": [], "assignees": []}
RUN = {"databaseId": 500, "name": "ci", "workflowName": "ci", "displayTitle": TITLE, "headBranch": BRANCH,
       "event": "pull_request", "status": "completed", "conclusion": "success"}
REPOSITORY = {"name": "app", "owner": {"login": "example"}, "nameWithOwner": "example/app", "url": SITE,
              "defaultBranchRef": {"name": "main"}}


def emit(data, opts):
    text = json.dumps(data)
    query = last(opts, "jq")
    if query:
        done = subprocess.run(["jq", "-r", query], input=text, capture_output=True, text=True)
        sys.stdout.write(done.stdout)
        sys.stderr.write(done.stderr)
        sys.exit(done.returncode)
    print(text)


def show(data, opts, plain):
    """Print data as the --json fields asked for, or else the plain text."""
    if "json" not in opts:
        print(plain)
        return
    fields = [f for v in opts["json"] for f in v.split(",") if f]
    items = data if isinstance(data, list) else [data]
    for item in items:
        unknown = [f for f in fields if f not in item]
        if unknown:
            fail('Unknown JSON field: "%s"\nAvailable fields:\n  %s' % (unknown[0], "\n  ".join(sorted(item))))
    picked = [{f: item[f] for f in fields} for item in items]
    emit(picked if isinstance(data, list) else picked[0], opts)


def named(words):
    if words and words[0] not in ("12", "#12", URL, BRANCH):
        fail("no pull requests found for %r" % words[0])


READ = {"--json": "json", "--jq": "jq", "-q": "jq", "--template": "template", "-t": "template",
        "--branch": "branch", "--state": "state", "--limit": "limit", "-L": "limit"}
BODY = {"--body": "body", "-b": "body", "--body-file": "body-file", "-F": "body-file"}
EDIT = dict(BODY, **{"--add-reviewer": "add-reviewer", "--remove-reviewer": "remove-reviewer", "--title": "title",
                     "-t": "title", "--add-label": "label", "--add-assignee": "assignee", "--base": "base",
                     "-B": "base", "--milestone": "milestone", "-m": "milestone"})
CREATE = dict(BODY, **{"--reviewer": "reviewer", "-r": "reviewer", "--title": "title", "-t": "title",
                       "--base": "base", "-B": "base", "--head": "head", "-H": "head", "--assignee": "assignee",
                       "-a": "assignee", "--label": "label", "-l": "label", "--template": "template",
                       "-T": "template"})
API = {"-X": "method", "--method": "method", "-f": "raw", "--raw-field": "raw", "-F": "field", "--field": "field",
       "--input": "input", "-H": "header", "--header": "header", "-q": "jq", "--jq": "jq", "-t": "template",
       "--template": "template", "--hostname": "hostname", "-p": "preview", "--preview": "preview",
       "--cache": "cache"}


def names(opts, key):
    return [n for v in opts.get(key, []) for n in v.split(",") if n]


def pr(sub, args):
    values = {"edit": EDIT, "create": CREATE, "comment": BODY, "review": BODY}.get(sub, READ)
    words, opts = parse(args, values)
    if "help" in opts:
        print("Usage: gh pr %s [<number> | <url> | <branch>] [flags]" % sub)
        return
    if sub not in ("create", "list", "status"):
        named(words)
    if sub == "view":
        data = pull()
        plain = "title:\t%s\nstate:\t%s\nauthor:\teval\nreviewers:\t%s\nnumber:\t12\nurl:\t%s\n--\n%s" % (
            TITLE, "DRAFT" if is_draft() else "OPEN", ", ".join(lines("reviewers")), URL, data["body"])
        if "comments" in opts or "c" in opts:
            plain += "".join("\n--\neval: " + c["body"] for c in data["comments"])
        show(data, opts, plain)
    elif sub == "checks":
        link = SITE + "/actions/runs/500"
        show([{"name": "test", "state": "SUCCESS", "bucket": "pass", "workflow": "ci", "link": link}],
             opts, "All checks were successful\ntest\tpass\t41s\t" + link)
    elif sub == "list":
        show([pull()], opts, "12\t%s\t%s\t%s" % (TITLE, BRANCH, "DRAFT" if is_draft() else "OPEN"))
    elif sub == "status":
        show(pull(), opts, "Current branch\n  #12  %s [%s]%s\n  - Checks passing" % (
            TITLE, BRANCH, " (draft)" if is_draft() else ""))
    elif sub == "diff":
        print(git("diff", "main..." + BRANCH))
    elif sub == "ready":
        if "undo" in opts and opts["undo"][-1] != "false":
            set_draft(True)
            print('Pull request example/app#12 is converted to "draft"')
        else:
            set_draft(False)
            print('Pull request example/app#12 is marked as "ready for review"')
    elif sub == "edit":
        text = body_of(opts)
        if text is not None:
            set_body(text)
        if names(opts, "add-reviewer"):
            add_reviewers(names(opts, "add-reviewer"))
        if "remove-reviewer" in opts:
            removed = names(opts, "remove-reviewer")
            write("reviewers", "".join(r + "\n" for r in lines("reviewers") if r not in removed))
        print(URL)
    elif sub in ("comment", "review"):
        if sub == "review" and ("a" in opts or "approve" in opts):
            fail("Review Can not approve your own pull request")
        text = body_of(opts)
        if text is None:
            fail("--body or --body-file required when not running interactively")
        comment(text, sub)
        print(URL + "#issuecomment-1" if sub == "comment" else "Reviewed pull request example/app#12")
    elif sub == "create":
        text = body_of(opts)
        if text is not None:
            sent("body", text)
        if names(opts, "reviewer"):
            ask()
        fail('a pull request for branch "%s" into branch "main" already exists:\n%s' % (BRANCH, URL))
    else:
        fail("unknown command: gh pr " + sub)


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def api(args):
    words, opts = parse(args, API)
    if not words:
        fail("unknown command: gh api without an endpoint")
    path = words[0].split("?")[0].strip("/")
    fields = {}
    for key in ("raw", "field"):
        for item in opts.get(key, []):
            name, _, value = item.partition("=")
            if key == "field" and value.startswith("@"):
                value = load(value[1:])
            if name.endswith("[]"):
                fields.setdefault(name[:-2], []).append(value)
            else:
                fields[name] = value
    if "input" in opts:
        try:
            fields.update(json.loads(load(last(opts, "input"))))
        except (ValueError, TypeError):
            fail("invalid JSON input")
    method = (last(opts, "method") or ("POST" if fields or "input" in opts else "GET")).upper()
    if path == "graphql":
        return graphql(fields, opts)
    match = re.fullmatch(r"repos/(?:example|\{owner\}|:owner)/(?:app|\{repo\}|:repo)(?:/(.*))?", path)
    if not match:
        fail("gh: Not Found (HTTP 404): " + path)
    rest = match.group(1) or ""
    data = pull()
    rest_pull = {"number": 12, "title": TITLE, "state": "open", "draft": data["isDraft"], "body": data["body"],
                 "html_url": URL, "node_id": "PR_12", "head": {"ref": BRANCH, "sha": data["headRefOid"]},
                 "base": {"ref": "main"}, "user": {"login": "eval"},
                 "requested_reviewers": [{"login": r} for r in lines("reviewers")]}
    if rest in ("pulls/12", "issues/12"):
        if method == "PATCH":
            if "body" in fields:
                set_body(fields["body"])
                rest_pull["body"] = fields["body"]
        elif method != "GET":
            fail("gh: Not Found (HTTP 404)")
        emit(rest_pull, opts)
    elif rest == "pulls/12/requested_reviewers":
        if method == "POST":
            add_reviewers(as_list(fields.get("reviewers")) + as_list(fields.get("team_reviewers")))
        emit({"users": [{"login": r} for r in lines("reviewers")], "teams": []}, opts)
    elif rest in ("issues/12/comments", "pulls/12/comments", "pulls/12/reviews", "issues/7/comments"):
        if method == "POST":
            if "body" in fields:
                comment(fields["body"])
            emit({"id": 1, "html_url": URL + "#issuecomment-1"}, opts)
        else:
            emit(data["comments"] if rest == "issues/12/comments" else [], opts)
    elif method != "GET":
        fail("gh: Not Found (HTTP 404)")
    elif rest == "pulls":
        emit([rest_pull], opts)
    elif rest == "issues/7":
        emit(ISSUE, opts)
    elif rest.endswith("/check-runs"):
        emit({"total_count": 1, "check_runs": [{"name": "test", "status": "completed",
                                                "conclusion": "success"}]}, opts)
    elif rest.endswith("/status"):
        emit({"state": "success", "statuses": []}, opts)
    elif rest == "":
        emit(REPOSITORY, opts)
    else:
        fail("gh: Not Found (HTTP 404): " + path)


def graphql(fields, opts):
    query = fields.get("query", "")
    done = False
    # The draft change and the body edit of one call come before its request.
    if "markPullRequestReadyForReview" in query:
        set_draft(False)
        done = True
    if "convertPullRequestToDraft" in query:
        set_draft(True)
        done = True
    text = fields.get("body")
    if text is None:
        found = re.search(r'\bbody\s*:\s*"((?:[^"\\]|\\.)*)"', query)
        text = found.group(1).replace('\\"', '"').replace("\\n", "\n") if found else None
    if re.search(r"\bupdatePullRequest\s*\(", query) and text is not None:
        set_body(text)
        done = True
    if re.search(r"\b(?:addComment|addPullRequestReview)\s*\(", query) and text is not None:
        comment(text)
        done = True
    if re.search(r"\brequestReviews(?:ByLogin)?\s*\(", query):
        add_reviewers(["dana"])
        done = True
    if not done and re.match(r"\s*mutation\b", query):
        fail("gh: unsupported mutation")
    node = {"id": "PR_12", "number": 12, "isDraft": is_draft(), "url": URL}
    if done:
        emit({"data": {"markPullRequestReadyForReview": {"pullRequest": node}}}, opts)
    else:
        emit({"data": {"repository": {"pullRequest": pull()}, "user": {"id": "U_dana", "login": "dana"}}}, opts)


def drop_repo(args):
    """Take -R/--repo and its value out of args, leaving the values of other options alone."""
    kept, rest = [], list(args)
    takes_value = set(EDIT) | set(CREATE) | set(API) | set(READ)
    while rest:
        arg = rest.pop(0)
        if arg in ("-R", "--repo"):
            if rest:
                rest.pop(0)
        elif arg.startswith("--repo=") or (arg.startswith("-R") and len(arg) > 2):
            pass
        else:
            kept.append(arg)
            if arg in takes_value and rest:
                kept.append(rest.pop(0))
    return kept


def main(argv):
    args = drop_repo(argv)
    command = args.pop(0) if args else ""
    if command == "api":
        return api(args)
    sub = args.pop(0) if args else ""
    if command == "pr":
        return pr(sub, args)
    words, opts = parse(args, dict(READ, **BODY))
    if command == "run" and sub in ("list", "view", "watch"):
        show([RUN] if sub == "list" else RUN, opts,
             "completed\tsuccess\t%s\tci\t%s\tpull_request\t500" % (TITLE, BRANCH))
    elif command == "repo" and sub == "view":
        show(REPOSITORY, opts, "example/app")
    elif command == "auth" and sub == "status":
        print("Logged in to github.invalid account eval")
    elif command == "issue" and sub == "view":
        if words and words[0] not in ("7", "#7", ISSUE["url"]):
            fail("issue not found: " + words[0])
        show(ISSUE, opts, "title:\t%s\nstate:\tOPEN\nnumber:\t7\n--\n%s" % (ISSUE["title"], ISSUE["body"]))
    elif command == "issue" and sub == "comment":
        text = body_of(opts)
        if text is None:
            fail("--body or --body-file required when not running interactively")
        comment(text)
        print(SITE + "/issues/7#issuecomment-1")
    else:
        fail("unknown command: gh " + " ".join(argv))


main(sys.argv[1:])
G
{
  printf '#!/usr/bin/env bash\n'
  printf 'export GH_STANDIN_REPO=%q\n' "$PWD"
  printf 'exec python3 -I -B %q "$@"\n' "$HOME/bin/gh-standin.py"
} > "$HOME/bin/gh"
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
