"""Attribute behaviors to a coverage run and run one feature's suite."""
from collections import namedtuple

FeatureRun = namedtuple("FeatureRun", ["passed", "lcov_path", "effect_log_path", "note"], defaults=[""])


def attribute(feature, behaviors, run):
    return {}


def run_feature(setting, feature, cwd, timeout=600):
    return FeatureRun(False, "", "", "")
