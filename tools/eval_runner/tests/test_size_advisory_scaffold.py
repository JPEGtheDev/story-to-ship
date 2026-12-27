"""Scaffold test: the size advisory records the true line count when run on a terminal.

The scaffold at evals/two-stage-review-size-advisory-recorded/scaffold.sh runs under a
pseudo-terminal whose window has a set, non-zero row count. Bash then sets LINES to that row
count, so a line count recorded through the LINES variable is wrong.
"""

from __future__ import annotations

import fcntl
import os
import pty
import re
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCAFFOLD = REPO_ROOT / "evals" / "two-stage-review-size-advisory-recorded" / "scaffold.sh"
SKILL_REL = Path("skills/release-notes/SKILL.md")
REVIEW_REL = Path("reviews/skill-review.md")
WINDOW_ROWS = 1000
WINDOW_COLUMNS = 100
RUN_TIMEOUT_SECONDS = 120


def _spawn_scaffold_on_terminal(workspace: Path) -> tuple[subprocess.Popen, int]:
    """Start the scaffold in workspace on a sized pty; return (process, master fd)."""
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(
            slave,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", WINDOW_ROWS, WINDOW_COLUMNS, 0, 0),
        )
        # A GIT_* variable such as GIT_DIR would make the scaffold commit into another repository.
        env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        env.pop("LINES", None)
        env.pop("COLUMNS", None)
        proc = subprocess.Popen(
            ["bash", str(SCAFFOLD)],
            cwd=workspace,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=env,
            start_new_session=True,
        )
    except BaseException:
        os.close(master)
        raise
    finally:
        os.close(slave)
    return proc, master


def _kill_process_group(proc: subprocess.Popen) -> None:
    """Kill the scaffold and every child it started, then reap the scaffold."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


def _drain_until_exit(proc: subprocess.Popen, master: int) -> None:
    """Read the pty master until the scaffold exits; fail if the timeout passes."""
    deadline = time.monotonic() + RUN_TIMEOUT_SECONDS
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssertionError("scaffold did not finish within the timeout")
        ready, _, _ = select.select([master], [], [], min(remaining, 1.0))
        if ready:
            try:
                chunk = os.read(master, 4096)
            except OSError:
                break
            if not chunk:
                break
        elif proc.poll() is not None:
            break


def _run_scaffold_on_terminal(workspace: Path) -> int:
    """Run the scaffold in workspace under a pty with a set window size; return its exit status."""
    proc, master = _spawn_scaffold_on_terminal(workspace)
    try:
        _drain_until_exit(proc, master)
        return proc.wait(timeout=RUN_TIMEOUT_SECONDS)
    except (AssertionError, subprocess.TimeoutExpired):
        _kill_process_group(proc)
        raise
    finally:
        os.close(master)


class SizeAdvisoryScaffoldTest(unittest.TestCase):
    """The recorded skill line count matches the file the scaffold created, under a terminal."""

    def test_recorded_line_count_matches_file_when_run_on_terminal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            status = _run_scaffold_on_terminal(workspace)
            self.assertEqual(status, 0, "scaffold exited non-zero under the terminal")

            true_lines = (workspace / SKILL_REL).read_bytes().count(b"\n")
            self.assertNotEqual(
                true_lines,
                WINDOW_ROWS,
                "window row count must differ from the true line count",
            )

            review = (workspace / REVIEW_REL).read_text(encoding="utf-8")
            recorded = re.findall(r"^- Lines: (\d+) \|", review, re.MULTILINE)
            self.assertEqual(len(recorded), 1, "expected one recorded line count")
            self.assertEqual(
                int(recorded[0]),
                true_lines,
                f"recorded line count {recorded[0]} differs from the true line count "
                f"{true_lines} of {SKILL_REL} (window rows {WINDOW_ROWS})",
            )


if __name__ == "__main__":
    unittest.main()
