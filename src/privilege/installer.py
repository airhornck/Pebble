from __future__ import annotations

"""
Prebuilt installer for pebble-escalate.exe.

Flow:
- download prebuilt binary from URL
- verify SHA256 (required)
- optionally verify Ed25519 signature (recommended)
- write into src/privilege/bin/pebble-escalate(.exe)
"""

import base64
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


@dataclass
class InstallSpec:
    url: str
    sha256_hex: str
    # Optional detached signature (base64). Signature is over the raw binary bytes.
    sig_b64: Optional[str] = None
    # Optional Ed25519 public key PEM (bytes). If provided, sig_b64 must be provided too.
    ed25519_public_key_pem: Optional[bytes] = None


def _normalize_sha256_hex(s: str) -> str:
    return "".join(s.strip().lower().split())


def compute_sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_sha256(data: bytes, expected_hex: str) -> None:
    expected = _normalize_sha256_hex(expected_hex)
    got = compute_sha256_hex(data)
    if got != expected:
        raise ValueError(f"sha256 mismatch: expected {expected}, got {got}")


def verify_ed25519_detached_sig(*, data: bytes, sig_b64: str, public_key_pem: bytes) -> None:
    sig = base64.b64decode(sig_b64)
    key = serialization.load_pem_public_key(public_key_pem)
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("public key is not Ed25519")
    key.verify(sig, data)


def download_bytes(url: str, *, timeout: int = 60) -> bytes:
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    return r.content


def default_dest_path() -> Path:
    # Keep consistent with EscalatorClient DEFAULT_ESCALATE_BIN resolution.
    exe_name = "pebble-escalate.exe" if _is_windows() else "pebble-escalate"
    return Path(__file__).resolve().parent / "bin" / exe_name


def install_prebuilt(spec: InstallSpec, *, dest: Optional[Path] = None, timeout: int = 60) -> Path:
    data = download_bytes(spec.url, timeout=timeout)
    verify_sha256(data, spec.sha256_hex)

    if spec.ed25519_public_key_pem is not None:
        if not spec.sig_b64:
            raise ValueError("sig_b64 required when ed25519_public_key_pem is provided")
        verify_ed25519_detached_sig(
            data=data, sig_b64=spec.sig_b64, public_key_pem=spec.ed25519_public_key_pem
        )

    out = dest or default_dest_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return out


def _is_windows() -> bool:
    import os

    return os.name == "nt"

