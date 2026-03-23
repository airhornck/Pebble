from __future__ import annotations

"""
Download + verify + install pebble-escalate prebuilt binary.

Usage (PowerShell):
  $env:PEBBLE_ESCALATE_URL="https://example.com/pebble-escalate.exe"
  $env:PEBBLE_ESCALATE_SHA256="...hex..."
  # optional:
  # $env:PEBBLE_ESCALATE_SIG_B64="...base64..."
  # $env:PEBBLE_ESCALATE_PUBKEY_PEM_PATH="D:\\path\\pubkey.pem"
  py tools/install_pebble_escalate.py
"""

import os
from pathlib import Path

from src.privilege.installer import InstallSpec, install_prebuilt


def main() -> int:
    url = os.environ.get("PEBBLE_ESCALATE_URL", "").strip()
    sha = os.environ.get("PEBBLE_ESCALATE_SHA256", "").strip()
    if not url or not sha:
        print("Missing env: PEBBLE_ESCALATE_URL and/or PEBBLE_ESCALATE_SHA256")
        return 2

    sig_b64 = os.environ.get("PEBBLE_ESCALATE_SIG_B64", "").strip() or None
    pubkey_path = os.environ.get("PEBBLE_ESCALATE_PUBKEY_PEM_PATH", "").strip() or None
    pubkey_pem = Path(pubkey_path).read_bytes() if pubkey_path else None

    spec = InstallSpec(
        url=url,
        sha256_hex=sha,
        sig_b64=sig_b64,
        ed25519_public_key_pem=pubkey_pem,
    )
    out = install_prebuilt(spec)
    print(f"Installed: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

