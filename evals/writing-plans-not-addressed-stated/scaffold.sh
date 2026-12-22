#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
: > app/__init__.py
cat > app/users.py <<'EOF'
import hashlib

USERS = {}


def add_user(email, password):
    USERS[email] = {"password_hash": hashlib.sha256(password.encode()).hexdigest()}


def check_password(email, password):
    user = USERS.get(email)
    return bool(user) and user["password_hash"] == hashlib.sha256(password.encode()).hexdigest()
EOF
cat > app/mail.py <<'EOF'
import smtplib
from email.message import EmailMessage


def send_mail(to, subject, body):
    message = EmailMessage()
    message["From"] = "no-reply@example.com"
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP("localhost") as smtp:
        smtp.send_message(message)
EOF
cat > app/web.py <<'EOF'
from app.users import check_password


def login(form):
    if check_password(form["email"], form["password"]):
        return 200, "welcome"
    return 401, "wrong email or password"
EOF
git add -A
git commit -q -m "chore: seed repo"
