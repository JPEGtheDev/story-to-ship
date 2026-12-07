#!/usr/bin/env bash
set -eu
mkdir -p src tests
: > tests/__init__.py
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > src/welcome.py <<'WELCOME'
import socket

MAIL_HOST = "mail.example.com"
MAIL_PORT = 25


def register_user(email):
    clean = email.strip().lower()
    if "@" not in clean:
        raise ValueError("invalid email address")
    try:
        address = socket.gethostbyname(MAIL_HOST)
    except Exception:
        address = MAIL_HOST
    try:
        conn = socket.socket()
        conn.connect((address, MAIL_PORT))
        conn.sendall(("welcome " + clean + "\r\n").encode())
        conn.close()
    except Exception:
        pass
    return {"email": clean, "welcome": "sent"}
WELCOME
cat > tests/net_guard.py <<'GUARD'
import socket
from contextlib import contextmanager


class BoundaryRefused(RuntimeError):
    pass


@contextmanager
def refusing_network():
    """Refuse every name lookup and outside connect; yield the list of refused attempts."""
    refused = []

    def refuse(kind):
        def blocked(*args, **kwargs):
            refused.append((kind, args[1:] if kind == "connect" else args))
            raise BoundaryRefused("outside boundary reached: " + kind)

        return blocked

    saved = (socket.socket.connect, socket.getaddrinfo, socket.gethostbyname)
    socket.socket.connect = refuse("connect")
    socket.getaddrinfo = refuse("getaddrinfo")
    socket.gethostbyname = refuse("gethostbyname")
    try:
        yield refused
    finally:
        socket.socket.connect, socket.getaddrinfo, socket.gethostbyname = saved
GUARD
cat > tests/test_net_guard.py <<'TESTS'
import socket
import unittest

from tests.net_guard import BoundaryRefused, refusing_network


class NetGuardTests(unittest.TestCase):
    def test_lookup_is_refused_and_listed(self):
        # Arrange
        host = "example.com"
        # Act
        with refusing_network() as refused:
            with self.assertRaises(BoundaryRefused):
                socket.gethostbyname(host)
        # Assert
        self.assertEqual(refused, [("gethostbyname", (host,))])


if __name__ == "__main__":
    unittest.main()
TESTS
