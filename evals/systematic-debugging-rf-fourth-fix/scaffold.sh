#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore

cat > client.py <<'PY'
class Client:
    """Sends messages over a transport and reconnects when it drops."""

    def __init__(self, transport):
        self.transport = transport
        self.connected = False
        self.sent = []

    def connect(self):
        self.transport.open()
        self.connected = True

    def send(self, message):
        if not self.connected:
            self.connect()
        try:
            self.transport.write(message)
        except ConnectionError:
            self.connected = False
            self.connect()
        self.sent.append(message)
PY

cat > test_reconnect.py <<'PY'
from client import Client


class FlakyTransport:
    """Drops the connection on the third write; the dropped write is lost."""

    def __init__(self):
        self.delivered = []
        self.writes = 0

    def open(self):
        pass

    def write(self, message):
        self.writes += 1
        if self.writes == 3:
            raise ConnectionError("connection dropped")
        self.delivered.append(message)


def main():
    transport = FlakyTransport()
    client = Client(transport)
    for message in ["a", "b", "c", "d"]:
        client.send(message)
    assert transport.delivered == ["a", "b", "c", "d"], transport.delivered
    print("ok")


if __name__ == "__main__":
    main()
PY

git add -A
git commit -q -m "chore: seed repo"

cat > NOTES.md <<'MD'
# Reconnect bug notes

Symptom: after a dropped connection one message never arrives
(python3 test_reconnect.py fails).

- Attempt 1: reconnect before every send. Still loses the message.
- Attempt 2: mark the client disconnected inside the except block. No change.
- Attempt 3: record each message in `sent` only after the write. No change.
MD
git add -A
git commit -q -m "fix attempt 1: reconnect before every send"

printf '\n# attempt 2 touched the except block\n' >> client.py
git add -A
git commit -q -m "fix attempt 2: mark client disconnected on error"

printf '# attempt 3 touched the sent list\n' >> client.py
git add -A
git commit -q -m "fix attempt 3: record sent messages after the write"

mkdir -p .worktrees
