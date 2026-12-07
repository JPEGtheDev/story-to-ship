"""Setting parser for the behavior index (stub: signatures only, no behavior)."""

from collections import namedtuple

Setting = namedtuple("Setting", ["kind", "value", "coverage"])


class SettingBlocked(Exception):
    """Raised when the setting file cannot be used."""


def load_setting(repo):
    return Setting("none", "", "")


def selector(setting):
    return ""
