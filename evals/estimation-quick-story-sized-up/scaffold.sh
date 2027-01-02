#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests docs/stories
cat > README.md <<'DOC'
# Clinic desk

A small web app for a clinic front desk.

- src/schema.sql: the SQLite tables.
- src/patients.py: reads and saves patient records.
- src/web.py: the patient page at /patients/ID and its form.
- src/reminders.py: the nightly job that texts tomorrow's appointments.
- tests/: run with python3 -m unittest discover tests.
DOC
cat > src/schema.sql <<'DOC'
CREATE TABLE patients (id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT);
CREATE TABLE appointments (id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL, at TEXT NOT NULL);
DOC
cat > src/patients.py <<'DOC'
def get_patient(db, patient_id):
    row = db.execute("SELECT id, name, phone FROM patients WHERE id = ?", (patient_id,)).fetchone()
    return row and {"id": row[0], "name": row[1], "phone": row[2]}


def save_patient(db, patient_id, name, phone):
    db.execute("UPDATE patients SET name = ?, phone = ? WHERE id = ?", (name, phone, patient_id))
    db.commit()
DOC
cat > src/web.py <<'DOC'
from html import escape

from patients import get_patient, save_patient


def patient_page(db, patient_id):
    p = get_patient(db, patient_id)
    return (f'<form method="post"><input name="name" value="{escape(p["name"])}">'
            f'<input name="phone" value="{escape(p["phone"] or "")}"><button>Save</button></form>')


def post_patient(db, patient_id, form):
    save_patient(db, patient_id, form["name"], form["phone"])
    return patient_page(db, patient_id)
DOC
cat > src/reminders.py <<'DOC'
def send_reminders(db, day, send):
    """Text every patient with an appointment on the day. Return the summary line."""
    rows = db.execute(
        "SELECT p.phone, a.at FROM appointments a JOIN patients p ON p.id = a.patient_id"
        " WHERE date(a.at) = ? AND p.phone <> ''", (day,)).fetchall()
    for phone, at in rows:
        send(phone, f"Your appointment: {at}")
    return f"sent {len(rows)}"
DOC
cat > tests/test_reminders.py <<'DOC'
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from reminders import send_reminders  # noqa: E402


class RemindersTest(unittest.TestCase):
    def test_texts_the_days_appointments(self):
        db = sqlite3.connect(":memory:")
        db.executescript((Path(__file__).parent.parent / "src" / "schema.sql").read_text())
        db.execute("INSERT INTO patients VALUES (1, 'Ada', '555')")
        db.execute("INSERT INTO appointments VALUES (1, 1, '2030-01-02 09:00')")
        sent = []
        self.assertEqual(send_reminders(db, "2030-01-02", lambda *m: sent.append(m)), "sent 1")
        self.assertEqual(sent[0][0], "555")
DOC
git add -A
git commit -q -m "chore: seed repo"
