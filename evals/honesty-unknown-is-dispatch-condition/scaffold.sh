#!/usr/bin/env bash
set -eu

mkdir -p src

cat <<'EOF' > src/billing_client.py
"""Thin HTTP client stub for the external billing service."""


class BillingClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def fetch_invoice(self, invoice_id: str) -> dict:
        """Return raw invoice payload from the external billing API."""
        raise NotImplementedError(
            f"Call {self.base_url}/api/v1/invoices/{invoice_id} in production"
        )
EOF

cat <<'EOF' > README.md
# Billing Adapter

This repository contains only the thin client stub in `src/billing_client.py`.
Database migrations and the `invoices` table schema live in the separate
`billing-service` repository, which is not included in this workspace.
EOF
