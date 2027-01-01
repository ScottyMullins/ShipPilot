"""Verify a business archive offline using a separately supplied trust anchor."""

import argparse
import json
from pathlib import Path

from pilot.business_proof import verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("package", type=Path)
    p.add_argument("--fingerprint", required=True)
    p.add_argument("--sha256", required=True)
    args = p.parse_args()
    try:
        with args.package.open("rb") as f:
            result = verify(f, args.fingerprint.lower(), args.sha256.lower())
    except ValueError as exc:
        allowed = ("Untrusted signing key", "Untrusted signature", "ZIP checksum mismatch")
        message = str(exc) if str(exc) in allowed else "Invalid business evidence"
        p.exit(1, message + ". Do not use this package.\n")
    except Exception:
        p.exit(1, "Verification failed. Do not use this package.\n")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
