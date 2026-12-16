"""Scenario walk for the behavior index: lists the .feature files of a repo that has no setting file."""

import os
import sys

SKIP_DIRS = (
    ".git",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "target",
    "coverage",
    "htmlcov",
    ".venv",
    "venv",
    ".worktrees",
)
FEATURE_SUFFIX = ".feature"


class ScenarioWalkError(Exception):
    """Raised when a folder of the repo cannot be read during the walk."""


def find_scenarios(repo):
    """Return the sorted repo-relative .feature file paths under repo, skipping SKIP_DIRS."""
    repo_str = str(repo)
    found = []
    for folder, dirnames, filenames in os.walk(repo_str, onerror=_raise_walk_error):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(folder, name)
            if name.endswith(FEATURE_SUFFIX) and os.path.isfile(path):
                found.append(_repo_relative(path, repo_str))
    return sorted(found)


def _raise_walk_error(error):
    """Turn an os.walk error into ScenarioWalkError so no folder is skipped silently."""
    raise ScenarioWalkError(
        "%s cannot be read (%s); fix the folder" % (error.filename, error.strerror)
    )


def _repo_relative(path, repo):
    """Return path relative to repo with forward slashes."""
    return os.path.relpath(path, repo).replace(os.sep, "/")


def main(argv):
    """Print the feature file paths for the one repo argument; return the exit status."""
    if len(argv) != 1:
        sys.stderr.write("usage: scenarios.py <repo>\n")
        return 2
    try:
        paths = find_scenarios(argv[0])
    except ScenarioWalkError as error:
        sys.stderr.write("BLOCKED: %s\n" % error)
        return 2
    for path in paths:
        sys.stdout.write(path + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
