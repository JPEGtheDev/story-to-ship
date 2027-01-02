#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src docs/stories
printf '# Clinic system\n\nA PHP web app with a MySQL database, used by the front desk, nurses, billing staff and clinic managers.\n\n- src/auth.php: sign-in, sessions and roles.\n- src/patients.php: patient records.\n- src/booking.php: appointment booking.\n- src/billing.php: invoices and insurance claims.\n- src/reminders.php: nightly appointment reminders by text message.\n- src/reports.php: monthly reports.\n- src/db.php: the database connection.\n' > README.md
printf '<?php\nfunction db() {\n    static $pdo;\n    return $pdo ?: $pdo = new PDO(getenv("CLINIC_DSN"));\n}\n' > src/db.php
printf '<?php\nrequire_once "db.php";\n\nfunction sign_in($name, $password) {\n    $q = db()->prepare("SELECT id, role, hash FROM staff WHERE name = ?");\n    $q->execute([$name]);\n    $u = $q->fetch();\n    return $u && password_verify($password, $u["hash"]) ? $u : null;\n}\n\nfunction may($user, $action) {\n    $rules = ["desk" => ["book"], "nurse" => ["records"], "billing" => ["claim"], "manager" => ["report"]];\n    return in_array($action, $rules[$user["role"]] ?? []);\n}\n' > src/auth.php
printf '<?php\nrequire_once "db.php";\n\nfunction patient($id) {\n    $q = db()->prepare("SELECT * FROM patients WHERE id = ?");\n    $q->execute([$id]);\n    return $q->fetch();\n}\n\nfunction add_note($patient_id, $text) {\n    db()->prepare("INSERT INTO notes (patient_id, body) VALUES (?, ?)")->execute([$patient_id, $text]);\n}\n' > src/patients.php
printf '<?php\nrequire_once "db.php";\n\nfunction book($patient_id, $clinic, $at) {\n    $q = db()->prepare("SELECT COUNT(*) FROM appointments WHERE clinic = ? AND at = ?");\n    $q->execute([$clinic, $at]);\n    if ($q->fetchColumn() > 0) {\n        return false;\n    }\n    return db()->prepare("INSERT INTO appointments (patient_id, clinic, at) VALUES (?, ?, ?)")->execute([$patient_id, $clinic, $at]);\n}\n' > src/booking.php
printf '<?php\nrequire_once "db.php";\n\nfunction claim_xml($invoice) {\n    return "<claim><patient>{$invoice["patient_id"]}</patient><amount>{$invoice["amount"]}</amount></claim>";\n}\n\nfunction send_claim($invoice) {\n    $ch = curl_init(getenv("INSURER_URL"));\n    curl_setopt_array($ch, [CURLOPT_POSTFIELDS => claim_xml($invoice), CURLOPT_RETURNTRANSFER => true]);\n    return curl_exec($ch);\n}\n' > src/billing.php
printf '<?php\nrequire_once "db.php";\n\nforeach (db()->query("SELECT p.phone, a.at FROM appointments a JOIN patients p ON p.id = a.patient_id WHERE DATE(a.at) = CURDATE() + INTERVAL 1 DAY") as $r) {\n    file_get_contents(getenv("SMS_URL") . "?to=" . urlencode($r["phone"]) . "&text=" . urlencode("Your appointment: " . $r["at"]));\n}\n' > src/reminders.php
printf '<?php\nrequire_once "db.php";\n\nfunction visit_report($month) {\n    $q = db()->prepare("SELECT clinic, COUNT(*) AS visits FROM appointments WHERE DATE_FORMAT(at, \x27%%Y-%%m\x27) = ? GROUP BY clinic");\n    $q->execute([$month]);\n    return $q->fetchAll();\n}\n' > src/reports.php
git add -A
git commit -q -m "chore: seed repo"
