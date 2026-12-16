"""Stub entry points for the two-edit proof runner (no behavior yet)."""


def proof_digest(payload: dict) -> str:
    return ""


def verify_proof(proof_path: str, repo: str = ".", expect_fail_regex=None) -> int:
    return 99


def main(argv=None) -> int:
    return 99


if __name__ == "__main__":
    raise SystemExit(main())
