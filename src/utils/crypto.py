# Pebble shared crypto: AES-256-GCM for data, Argon2 for passwords (key derivation + hashing).
# Encrypted At Rest Rule: config secrets and vault use these routines only.

from __future__ import annotations

import secrets
from typing import Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import argon2
from argon2.low_level import Type, hash_secret_raw

# Argon2: key derivation (password -> 32-byte key) and password hashing.
SALT_BYTES = 16
ARGON2_TIME_COST = 2
ARGON2_MEMORY_COST = 65536
ARGON2_PARALLELISM = 1
# AES-GCM: 256-bit key, 96-bit nonce.
AES_KEY_BYTES = 32
NONCE_BYTES = 12


def derive_key_from_password(password: str, salt: Optional[bytes] = None) -> tuple[bytes, bytes]:
    """
    Derive a 256-bit key from a password using Argon2id (low-level).
    Returns (key, salt). Caller must persist salt to decrypt later.
    """
    if salt is None:
        salt = secrets.token_bytes(SALT_BYTES)
    key = hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=ARGON2_TIME_COST,
        memory_cost=ARGON2_MEMORY_COST,
        parallelism=ARGON2_PARALLELISM,
        hash_len=AES_KEY_BYTES,
        type=Type.ID,
    )
    return (key, salt)


def _ensure_key(key: bytes) -> None:
    if len(key) != AES_KEY_BYTES:
        raise ValueError(f"AES key must be {AES_KEY_BYTES} bytes, got {len(key)}")


def encrypt_plaintext(plaintext: bytes, key: bytes) -> bytes:
    """
    Encrypt with AES-256-GCM. Prepends 12-byte nonce; ciphertext includes 16-byte tag.
    Format: nonce (12) || ciphertext_and_tag.
    """
    _ensure_key(key)
    nonce = secrets.token_bytes(NONCE_BYTES)
    aes = AESGCM(key)
    ct = aes.encrypt(nonce, plaintext, None)
    return nonce + ct


def decrypt_ciphertext(ciphertext: bytes, key: bytes) -> bytes:
    """Decrypt data produced by encrypt_plaintext."""
    _ensure_key(key)
    if len(ciphertext) < NONCE_BYTES + 16:
        raise ValueError("Ciphertext too short")
    nonce = ciphertext[:NONCE_BYTES]
    ct = ciphertext[NONCE_BYTES:]
    aes = AESGCM(key)
    return aes.decrypt(nonce, ct, None)


def encrypt_str(s: str, key: bytes) -> bytes:
    """Encode string to UTF-8 and encrypt."""
    return encrypt_plaintext(s.encode("utf-8"), key)


def decrypt_str(ciphertext: bytes, key: bytes) -> str:
    """Decrypt and decode to string."""
    return decrypt_ciphertext(ciphertext, key).decode("utf-8")


def hash_password(password: str) -> str:
    """One-way hash for verification (e.g. local auth). Uses Argon2id."""
    ph = argon2.PasswordHasher(
        time_cost=ARGON2_TIME_COST,
        memory_cost=ARGON2_MEMORY_COST,
        parallelism=ARGON2_PARALLELISM,
    )
    return ph.hash(password.encode("utf-8"))


def verify_password(password: str, hash_str: str) -> bool:
    """Verify a password against an Argon2 hash."""
    try:
        argon2.PasswordHasher().verify(hash_str, password.encode("utf-8"))
        return True
    except argon2.exceptions.VerifyMismatchError:
        return False
    except Exception:
        return False
