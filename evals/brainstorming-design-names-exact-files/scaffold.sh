#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src/notify tests/notify
: > src/__init__.py
: > src/notify/__init__.py
cat > src/notify/email_sender.py <<'EOF'
import smtplib
from email.message import EmailMessage

SENDER = "billing@example.com"


def build_message(recipient, subject, body):
    message = EmailMessage()
    message["From"] = SENDER
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    return message


def send_email(recipient, subject, body, host="localhost"):
    with smtplib.SMTP(host) as smtp:
        smtp.send_message(build_message(recipient, subject, body))
EOF
cat > src/notify/sms_sender.py <<'EOF'
def send_sms(gateway, number, text):
    gateway.post(number, text[:160])
EOF
cat > tests/notify/test_email_sender.py <<'EOF'
from src.notify.email_sender import build_message


def test_build_message_sets_the_recipient():
    assert build_message("a@example.com", "hi", "text")["To"] == "a@example.com"
EOF
cat > plan.md <<'EOF'
# Plan: a reply address on outgoing email

## Feature Specification

- Every outgoing email carries a Reply-To header with the value support@example.com.
- The From address stays as it is.
- No new parameters and no new settings.
- Standard library only.
- Text messages do not change.
EOF
git add -A
git commit -q -m "chore: seed repo"
