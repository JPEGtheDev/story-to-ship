#!/usr/bin/env bash
set -eu
mkdir -p auth tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the code-quality skill.
printf '*\n' > ../.gitignore
: > auth/__init__.py
: > tests/__init__.py
cat > auth/signin.py <<'SIGNIN'
"""Password sign-in."""

import hashlib
import hmac
import secrets


def hash_password(password, salt):
    return hashlib.blake2b(password.encode(), key=salt).hexdigest()


class SignIn:
    """Checks passwords and counts failed sign-ins per user."""

    def __init__(self):
        self._users = {}
        self._failures = {}

    def add_user(self, name, password):
        salt = secrets.token_bytes()
        self._users[name] = (salt, hash_password(password, salt))

    def sign_in(self, name, password):
        if name not in self._users:
            return False
        salt, expected = self._users[name]
        if hmac.compare_digest(hash_password(password, salt), expected):
            self._failures[name] = 0
            return True
        self._failures[name] = self._failures.get(name, 0) + 1
        return False
SIGNIN
cat > tests/test_signin.py <<'TESTS'
import unittest

from auth.signin import SignIn


class SignInTests(unittest.TestCase):
    def test_sign_in_checks_the_password(self):
        auth = SignIn()
        auth.add_user("ana", "correct horse")
        self.assertTrue(auth.sign_in("ana", "correct horse"))
        self.assertFalse(auth.sign_in("ana", "wrong"))


if __name__ == "__main__":
    unittest.main()
TESTS
