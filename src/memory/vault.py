from __future__ import annotations

"""
Vault: encrypted-at-rest memory store.

Plan mentions SQLCipher; on Windows dev env we provide an app-level encryption layer:
- SQLite stores only ciphertext blobs
- AES-256-GCM key derived from a vault password (Argon2id via utils.crypto)

This keeps plaintext out of the DB file while preserving a simple API for Phase 4.
"""

import base64
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from src.utils.crypto import decrypt_ciphertext, derive_key_from_password, encrypt_plaintext


@dataclass
class VaultItem:
    key: str
    value: str


class Vault:
    def __init__(self, db_path: Path, key: bytes) -> None:
        self.db_path = Path(db_path)
        self._key = key
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @classmethod
    def from_password(cls, db_path: Path, password: str, salt_path: Optional[Path] = None) -> "Vault":
        """
        Derive DB encryption key from password; persist salt alongside db.
        """
        salt_path = salt_path or (Path(db_path).parent / ".vault_salt")
        if salt_path.exists():
            salt = salt_path.read_bytes()
            key, _ = derive_key_from_password(password, salt)
        else:
            key, salt = derive_key_from_password(password)
            salt_path.parent.mkdir(parents=True, exist_ok=True)
            salt_path.write_bytes(salt)
        return cls(Path(db_path), key)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self) -> None:
        with self._connect() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS vault_kv (
                    k TEXT PRIMARY KEY,
                    v BLOB NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS vault_facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tag TEXT,
                    v BLOB NOT NULL
                )
                """
            )

    def set(self, key: str, value: str) -> None:
        ct = encrypt_plaintext(value.encode("utf-8"), self._key)
        with self._connect() as con:
            con.execute("INSERT INTO vault_kv(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (key, ct))

    def get(self, key: str) -> Optional[str]:
        with self._connect() as con:
            row = con.execute("SELECT v FROM vault_kv WHERE k=?", (key,)).fetchone()
        if not row:
            return None
        pt = decrypt_ciphertext(row[0], self._key)
        return pt.decode("utf-8")

    def add_fact(self, fact: str, tag: Optional[str] = None) -> None:
        ct = encrypt_plaintext(fact.encode("utf-8"), self._key)
        with self._connect() as con:
            con.execute("INSERT INTO vault_facts(tag, v) VALUES(?, ?)", (tag, ct))

    def list_facts(self, tag: Optional[str] = None, limit: int = 20) -> List[str]:
        with self._connect() as con:
            if tag is None:
                rows = con.execute("SELECT v FROM vault_facts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            else:
                rows = con.execute(
                    "SELECT v FROM vault_facts WHERE tag=? ORDER BY id DESC LIMIT ?",
                    (tag, limit),
                ).fetchall()
        out: List[str] = []
        for (v,) in rows:
            out.append(decrypt_ciphertext(v, self._key).decode("utf-8"))
        return out

