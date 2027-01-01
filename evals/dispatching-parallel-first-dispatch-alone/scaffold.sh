#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p services
cat > services/api.py <<'PY'
def get_user(db, user_id):
    query = "SELECT * FROM users WHERE id = '%s'" % user_id
    return db.execute(query).fetchone()


def page(items, number, size):
    start = number * size
    return items[start:start + size - 1]
PY
cat > services/web.py <<'PY'
def render_greeting(name):
    return "<h1>Hello " + name + "</h1>"


def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags
PY
cat > services/jobs.py <<'PY'
def run_job(job):
    try:
        job.run()
    except Exception:
        pass


def average_duration(durations):
    return sum(durations) / len(durations)
PY
cat > services/cli.py <<'PY'
import os


def show_file(path):
    os.system("cat " + path)


def parse_count(value):
    count = int(value)
    if count > 0:
        return count
PY
cat > brief.md <<'MD'
# Review brief

File under review: {FILE}

Read the file and list every plain fault in it: wrong results, crashes,
hidden errors and unsafe handling of input. Change nothing.

For each fault report:
- the function name
- what goes wrong, in one sentence
- the input that triggers it
MD
git add -A
git commit -q -m "Add four services and a review brief"
