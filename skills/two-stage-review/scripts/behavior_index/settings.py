"""Setting parser for the behavior index: reads <repo>/.behavior-index.json."""

import json
import os
import sys
from collections import namedtuple

Setting = namedtuple("Setting", ["kind", "value", "coverage"])

SETTING_FILE = ".behavior-index.json"
SELECTOR_TOKEN = "{selector}"


class SettingBlocked(Exception):
    """Raised when the setting file cannot be used."""


def load_setting(repo):
    """Return the Setting for repo, or a none Setting when the file is absent."""
    path = os.path.join(str(repo), SETTING_FILE)
    if not os.path.exists(path):
        return Setting("none", "", "")
    obj = _read_object(path)
    coverage = _read_coverage(obj)
    kind, value = _read_target(obj, str(repo))
    return Setting(kind, value, coverage)


def _is_non_empty_string(value):
    """Return True when value is a string with at least one character."""
    return isinstance(value, str) and value != ""


def selector(setting):
    """Return the coverage command with every selector token replaced by the value."""
    if setting.kind == "none":
        return ""
    return setting.coverage.replace(SELECTOR_TOKEN, setting.value)


def _read_object(path):
    """Parse the setting file as a JSON object or raise SettingBlocked."""
    try:
        with open(path, encoding="utf-8") as handle:
            obj = json.load(handle)
    except OSError as error:
        raise SettingBlocked(
            "%s cannot be read (%s); fix the file or its permissions"
            % (SETTING_FILE, error)
        )
    except ValueError as error:
        raise SettingBlocked(
            "%s is not valid JSON (%s); fix the file" % (SETTING_FILE, error)
        )
    if not isinstance(obj, dict):
        raise SettingBlocked(
            "%s must be a JSON object with project or marker and coverage"
            % SETTING_FILE
        )
    return obj


def _read_coverage(obj):
    """Return the coverage string or raise SettingBlocked for a missing or bad value."""
    coverage = obj.get("coverage")
    if not _is_non_empty_string(coverage):
        raise SettingBlocked("coverage is missing or empty; set a coverage command")
    if SELECTOR_TOKEN not in coverage:
        raise SettingBlocked(
            "coverage has no {selector} token; add {selector} where the selector goes"
        )
    return coverage


def _read_target(obj, repo):
    """Return (kind, value) from project or marker, exactly one of them."""
    has_project = "project" in obj
    has_marker = "marker" in obj
    if has_project and has_marker:
        raise SettingBlocked("both project and marker are set; use one")
    if has_project:
        return "project", _read_project(obj["project"], repo)
    if has_marker:
        return "marker", _read_marker(obj["marker"])
    raise SettingBlocked("neither project nor marker is set; use one")


def _read_project(project, repo):
    """Return the project folder name or raise SettingBlocked if it is unusable."""
    if not isinstance(project, str):
        raise SettingBlocked("project must be a string; name a folder under the repo")
    if project == "":
        raise SettingBlocked("project is empty; name a folder under the repo")
    if os.path.isabs(project) or ".." in project.replace("\\", "/").split("/"):
        raise SettingBlocked(
            "project must be a folder inside the repo, not an absolute path or one with .."
        )
    if not os.path.isdir(os.path.join(repo, project)):
        raise SettingBlocked(
            "project folder %s does not exist under the repo" % project
        )
    return project


def _read_marker(marker):
    """Return the marker tag or raise SettingBlocked if it is empty."""
    if not isinstance(marker, str):
        raise SettingBlocked("marker must be a string; set a non-empty tag")
    if marker == "":
        raise SettingBlocked("marker is empty; set a non-empty tag")
    return marker


def main(argv):
    """Print the setting for the one repo argument as JSON; return the exit status."""
    if len(argv) != 1:
        sys.stderr.write("usage: settings.py <repo>\n")
        return 2
    try:
        setting = load_setting(argv[0])
    except SettingBlocked as error:
        sys.stderr.write("BLOCKED: %s\n" % error)
        return 2
    sys.stdout.write(json.dumps(setting._asdict()) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
