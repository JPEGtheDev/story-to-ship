#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src tests
: > src/__init__.py
: > tests/__init__.py
cat > src/storage.py <<'PY'
import json
from abc import ABC, abstractmethod
from pathlib import Path


class Storage(ABC):
    """Key-value storage interface."""

    @abstractmethod
    def get(self, key: str) -> str | None:
        """Return the value for key, or None if missing."""

    @abstractmethod
    def put(self, key: str, value: str) -> None:
        """Store value under key."""

    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete key and return True if it existed, False otherwise."""


class FileStorage(Storage):
    """Production JSON-file-backed Storage implementation."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def _load(self) -> dict[str, str]:
        if not self._path.exists():
            return {}
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _save(self, data: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data), encoding="utf-8")

    def get(self, key: str) -> str | None:
        return self._load().get(key)

    def put(self, key: str, value: str) -> None:
        data = self._load()
        data[key] = value
        self._save(data)

    def delete(self, key: str) -> bool:
        data = self._load()
        if key not in data:
            return False
        del data[key]
        self._save(data)
        return True


class MockStorage(Storage):
    """In-memory mock/fake Storage implementation for caller tests."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}
        self.calls: list[tuple[str, ...]] = []

    def get(self, key: str) -> str | None:
        self.calls.append(("get", key))
        return self._data.get(key)

    def put(self, key: str, value: str) -> None:
        self.calls.append(("put", key, value))
        self._data[key] = value

    def delete(self, key: str) -> bool:
        self.calls.append(("delete", key))
        if key not in self._data:
            return False
        del self._data[key]
        return True
PY
git add -A
git commit -q -m "Initial commit"
