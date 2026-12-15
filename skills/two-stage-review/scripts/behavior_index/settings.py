"""Setting parser for the behavior index: reads <repo>/.behavior-index.json or <repo>/docs/DOD.md."""

import json
import os
import re
import sys
from collections import namedtuple

Setting = namedtuple("Setting", ["kind", "value", "coverage"])

SETTING_FILE = ".behavior-index.json"
DOD_REL_PATH = os.path.join("docs", "DOD.md")
SELECTOR_TOKEN = "{selector}"
DOD_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
DOD_STAMP_RE = re.compile(r"^Stamp: v([1-9][0-9]*)\s*$")
DOD_CONDITIONAL_PREFIX = "CONDITIONAL | trigger: "
DOD_NA_PREFIX = "N/A | category: "
DOD_NA_CATEGORIES = ("target-absent", "covered-elsewhere", "repo-ruled-N/A")
TEST_FOLDERS_KEY = "test_folders"
TARGET_KEYS = ("project", "marker", "coverage")


class SettingBlocked(Exception):
    """Raised when the setting file cannot be used."""


def load_setting(repo):
    """Return the Setting for repo from config or docs/DOD.md, else none."""
    repo_str = str(repo)
    path = os.path.join(repo_str, SETTING_FILE)
    if os.path.exists(path):
        obj = _read_object(path)
        _read_test_folders(obj)
        if not _is_test_folders_only(obj):
            coverage = _read_coverage(obj)
            kind, value = _read_target(obj, repo_str)
            return Setting(kind, value, coverage)
    dod_path = os.path.join(repo_str, DOD_REL_PATH)
    if os.path.exists(dod_path):
        return _read_dod_setting(dod_path)
    return Setting("none", "", "")


def load_test_folders(repo):
    """Return the validated test_folders list for repo, or [] without a setting file."""
    path = os.path.join(str(repo), SETTING_FILE)
    if not os.path.exists(path):
        return []
    return _read_test_folders(_read_object(path))


def _is_test_folders_only(obj):
    """Return True when obj has test_folders and none of the project, marker or coverage keys."""
    return TEST_FOLDERS_KEY in obj and not any(key in obj for key in TARGET_KEYS)


def _read_dod_setting(dod_path):
    """Parse docs/DOD.md and return an exempt or none Setting."""
    text = _read_dod_text(dod_path)
    body_lines = _strip_dod_frontmatter(text.splitlines())
    rulings = _parse_dod_rulings(body_lines)
    bdd_na_category = None
    seen_bdd = False
    for ruling in rulings:
        key, category = _parse_dod_ruling_entry(ruling)
        if key != "bdd-tests":
            continue
        if seen_bdd:
            raise SettingBlocked("docs/DOD.md has duplicate bdd-tests rulings")
        seen_bdd = True
        bdd_na_category = category
    if bdd_na_category is not None:
        return Setting("exempt", bdd_na_category, "")
    return Setting("none", "", "")


def _read_dod_text(path):
    """Read docs/DOD.md as UTF-8 text or raise SettingBlocked."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise SettingBlocked("docs/DOD.md cannot be read (%s); fix the file" % error)


def _strip_dod_frontmatter(lines):
    """Strip optional leading YAML frontmatter or raise SettingBlocked if unclosed."""
    if not lines or lines[0].rstrip() != "---":
        return lines
    for index in range(1, len(lines)):
        if lines[index].rstrip() == "---":
            return lines[index + 1:]
    raise SettingBlocked("docs/DOD.md has unclosed YAML frontmatter")


def _trim_dod_stamp(body_lines):
    """Verify trailing Stamp: vN line and return body lines before it."""
    end = len(body_lines)
    while end > 0 and not body_lines[end - 1].strip():
        end -= 1
    if end == 0:
        raise SettingBlocked("docs/DOD.md body is empty")
    if not DOD_STAMP_RE.match(body_lines[end - 1]):
        raise SettingBlocked(
            "docs/DOD.md must end with a valid Stamp: vN line (v1 or higher)"
        )
    return body_lines[:end - 1]


def _parse_dod_rulings(body_lines):
    """Return joined ruling lines from docs/DOD.md body or raise SettingBlocked."""
    rulings = []
    seen_ratified = False
    can_continue = False
    for line in _trim_dod_stamp(body_lines):
        if not line.strip():
            can_continue = False
        elif line[0].isspace():
            if not can_continue:
                raise SettingBlocked("docs/DOD.md has an orphan continuation line")
            rulings[-1] = rulings[-1] + " " + line.strip()
        elif line.startswith("- "):
            rulings.append(line[2:])
            can_continue = True
        elif not rulings and not seen_ratified and line.startswith("Ratified against "):
            seen_ratified = True
            can_continue = False
        else:
            raise SettingBlocked("docs/DOD.md has an unexpected line: %s" % line)
    return rulings


def _parse_dod_ruling_entry(ruling):
    """Validate one ruling line and return (key, na_category_or_none)."""
    if ": " not in ruling:
        raise SettingBlocked("docs/DOD.md ruling is missing ': ': %s" % ruling)
    key, value = ruling.split(": ", 1)
    if not DOD_KEY_RE.match(key):
        raise SettingBlocked("docs/DOD.md has an invalid key: %s" % key)
    return key, _parse_dod_ruling_value(value)


def _parse_dod_ruling_value(value):
    """Validate a ruling value and return its N/A category or None."""
    if value.rstrip() == "ALWAYS":
        return None
    if value.startswith(DOD_CONDITIONAL_PREFIX):
        if value[len(DOD_CONDITIONAL_PREFIX):].strip():
            return None
        raise SettingBlocked("docs/DOD.md CONDITIONAL ruling has an empty trigger")
    if value.startswith(DOD_NA_PREFIX):
        return _parse_dod_na_value(value[len(DOD_NA_PREFIX):])
    raise SettingBlocked("docs/DOD.md ruling has an invalid form: %s" % value)


def _parse_dod_na_value(rest):
    """Validate an N/A ruling suffix and return its category."""
    category_part, sep, elaboration = rest.partition("|")
    if not sep:
        category = rest.strip()
        if category in DOD_NA_CATEGORIES:
            return category
        raise SettingBlocked("docs/DOD.md N/A ruling has an invalid category: %s" % rest)
    category = category_part[:-1] if category_part.endswith(" ") else ""
    if category not in DOD_NA_CATEGORIES or not elaboration.strip():
        raise SettingBlocked(
            "docs/DOD.md N/A ruling has an invalid category or empty elaboration"
        )
    return category


def _is_non_empty_string(value):
    """Return True when value is a string with at least one character."""
    return isinstance(value, str) and value != ""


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


def _read_test_folders(obj):
    """Return the validated test_folders list from obj, or [] when the key is absent."""
    if TEST_FOLDERS_KEY not in obj:
        return []
    folders = obj[TEST_FOLDERS_KEY]
    if not isinstance(folders, list):
        raise SettingBlocked("test_folders must be a list of folder globs")
    return [_read_test_folder(folder) for folder in folders]


def _read_test_folder(folder):
    """Return one test folder with its trailing slash stripped or raise SettingBlocked."""
    if not _is_non_empty_string(folder) or _is_unsafe_test_folder(folder):
        raise SettingBlocked(
            "test_folders entries must be non-empty relative folders with no .. "
            "segment, no leading ./ and no backslash"
        )
    stripped = folder.rstrip("/")
    if stripped == "":
        raise SettingBlocked("test_folders entry %r names no folder" % folder)
    return stripped


def _is_unsafe_test_folder(folder):
    """Return True when a test folder is absolute, starts with ./, has a backslash or a .. segment."""
    return (
        os.path.isabs(folder)
        or folder.startswith("./")
        or "\\" in folder
        or ".." in folder.split("/")
    )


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
