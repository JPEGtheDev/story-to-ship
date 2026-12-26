"""Read Bash command text into simple commands for the bash_command grader (stub)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    """One simple shell command: its argv and the paths it writes."""

    argv: tuple[str, ...]
    writes: tuple[str, ...]


class UnreadableCommand(ValueError):
    """Raised when command text cannot be read into simple commands."""


def read_commands(text: str) -> list[Command]:
    """Return the simple commands of text in the order a shell would run them (stub)."""
    return []
