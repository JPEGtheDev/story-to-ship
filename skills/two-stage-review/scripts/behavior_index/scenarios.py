"""Scenario walk for the behavior index: lists the .feature files of a repo that has no setting file."""

import sys


def find_scenarios(repo):
    """Return the scenario .feature files found under repo, or [] as a stub."""
    return []


def main(argv):
    """Walk the one repo argument for scenarios and return the exit status."""
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
