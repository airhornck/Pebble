# Pebble secrets manager: encrypt/decrypt sensitive config values at rest.
# Detects keys matching _key, _secret, etc.; encrypts before write, decrypts on load.

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from src.config.schema import PEBBLE_HOME, SENSITIVE_KEY_PATTERNS
from src.utils.crypto import decrypt_str, encrypt_str, derive_key_from_password


def _is_sensitive_key(key: str) -> bool:
    """True if key matches any sensitive pattern (case-insensitive)."""
    k = key.lower()
    return any(p in k for p in SENSITIVE_KEY_PATTERNS)


def _traverse_encrypt(obj: Any, key: bytes) -> Any:
    """Recursively encrypt string values under sensitive keys. Returns new dict/list."""
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        for k, v in obj.items():
            if _is_sensitive_key(k) and isinstance(v, str) and v.strip():
                # Store as encrypted blob: we use a simple marker + base64-like storage
                # Actual format: {"_enc": true, "v": "<base64 ciphertext>"}
                raw = encrypt_str(v, key)
                import base64
                out[k] = {"_enc": True, "v": base64.b64encode(raw).decode("ascii")}
            else:
                out[k] = _traverse_encrypt(v, key)
        return out
    if isinstance(obj, list):
        return [_traverse_encrypt(i, key) for i in obj]
    return obj


def _traverse_decrypt(obj: Any, key: bytes) -> Any:
    """Recursively decrypt values that have _enc marker."""
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        for k, v in obj.items():
            if isinstance(v, dict) and v.get("_enc") is True and "v" in v:
                import base64
                raw = base64.b64decode(v["v"].encode("ascii"))
                out[k] = decrypt_str(raw, key)
            else:
                out[k] = _traverse_decrypt(v, key)
        return out
    if isinstance(obj, list):
        return [_traverse_decrypt(i, key) for i in obj]
    return obj


class SecretsManager:
    """
    Holds encryption key (derived from master password) and salt.
    Salt is stored next to the encrypted config so we can derive the same key on load.
    """

    def __init__(self, key: bytes, salt: bytes) -> None:
        self._key = key
        self._salt = salt

    @classmethod
    def from_password(cls, password: str, salt_path: Optional[Path] = None) -> "SecretsManager":
        """Load or create salt from salt_path; derive key from password."""
        if salt_path and salt_path.exists():
            salt = salt_path.read_bytes()
        else:
            key, salt = derive_key_from_password(password)
            if salt_path:
                salt_path.parent.mkdir(parents=True, exist_ok=True)
                salt_path.write_bytes(salt)
            return cls(key, salt)
        key, _ = derive_key_from_password(password, salt)
        return cls(key, salt)

    def encrypt_config(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Return a new dict with sensitive values replaced by encrypted blobs."""
        return _traverse_encrypt(data, self._key)

    def decrypt_config(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Return a new dict with _enc blobs decrypted back to strings."""
        return _traverse_decrypt(data, self._key)


# Salt file stored next to encrypted config (e.g. configs/.salt).
DEFAULT_SALT_PATH = PEBBLE_HOME / "configs" / ".salt"
