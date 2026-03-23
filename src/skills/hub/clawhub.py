from __future__ import annotations

"""
ClawHub integration (read-only).

We do NOT import OpenClaw code. We only reuse ClawHub's public HTTP API.
Reference (API routes): openclaw/clawhub `packages/schema/src/routes.ts`.

Install model:
- Skills are installed into `skills_repo/<slug>/` (folder per skill).
- The downloaded skill pack must be signed (Ed25519) by a trusted publisher key.
- We verify signature over the ZIP bytes (detached signature).
"""

import base64
import hashlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


DEFAULT_REGISTRY = "https://clawhub.ai"


@dataclass
class ClawHubSearchItem:
    slug: str
    display_name: Optional[str] = None
    summary: Optional[str] = None
    score: Optional[float] = None
    updated_at: Optional[int] = None


class ClawHubClient:
    def __init__(self, registry: Optional[str] = None, timeout: int = 30) -> None:
        self.registry = (registry or DEFAULT_REGISTRY).rstrip("/")
        self.timeout = timeout

    def search(self, q: str, *, limit: int = 10) -> List[ClawHubSearchItem]:
        # ClawHub v1 API: GET /api/v1/search?q=...
        url = f"{self.registry}/api/v1/search"
        r = requests.get(url, params={"q": q}, timeout=self.timeout)
        r.raise_for_status()
        obj = r.json()
        results = obj.get("results", []) if isinstance(obj, dict) else []
        items: List[ClawHubSearchItem] = []
        for row in results[: max(1, limit)]:
            if not isinstance(row, dict):
                continue
            slug = row.get("slug")
            if not slug:
                continue
            items.append(
                ClawHubSearchItem(
                    slug=str(slug),
                    display_name=row.get("displayName"),
                    summary=row.get("summary"),
                    score=row.get("score"),
                    updated_at=row.get("updatedAt"),
                )
            )
        return items

    def download_zip(self, slug: str, *, tag: str = "latest") -> bytes:
        """
        Download a skill pack zip.
        ClawHub CLI docs mention: GET /api/v1/download (zip). Query params vary by deployment;
        slug is required; tag is best-effort.
        """
        url = f"{self.registry}/api/v1/download"
        r = requests.get(url, params={"slug": slug, "tag": tag}, timeout=self.timeout)
        r.raise_for_status()
        return r.content


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_ed25519_sig_over_bytes(*, data: bytes, sig_b64: str, public_key_pem: bytes) -> None:
    sig = base64.b64decode(sig_b64)
    key = serialization.load_pem_public_key(public_key_pem)
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("public key is not Ed25519")
    key.verify(sig, data)


def load_trust_config(path: Path) -> dict:
    if not path.exists():
        return {}
    data = path.read_text(encoding="utf-8")
    return yaml.safe_load(data) or {}


def resolve_signer_for_slug(trust_cfg: dict, slug: str) -> Optional[bytes]:
    """
    从 trust.yaml 中选择一个允许该 slug 的 signer，返回其 PEM 字节。
    """
    claw_cfg = trust_cfg.get("clawhub", {}) if isinstance(trust_cfg, dict) else {}
    if not claw_cfg.get("require_signature", True):
        return None
    signers = claw_cfg.get("trusted_signers", []) or []
    for s in signers:
        if not isinstance(s, dict):
            continue
        allowed = s.get("allowed_slugs") or []
        if "*" not in allowed and slug not in allowed:
            continue
        pem_path = s.get("pubkey_pem_path")
        if not pem_path:
            continue
        pem_file = Path(pem_path)
        if not pem_file.exists():
            continue
        return pem_file.read_bytes()
    raise ValueError(f"No trusted signer configured for slug={slug!r} in trust.yaml")


def install_skill_zip(
    *,
    slug: str,
    zip_bytes: bytes,
    dest_skills_repo: Path,
    sig_b64: str,
    public_key_pem: bytes,
) -> Path:
    """
    Verify signature then extract zip into skills_repo/<slug>/.
    Requires SKILL.md to exist in extracted folder.
    """
    verify_ed25519_sig_over_bytes(data=zip_bytes, sig_b64=sig_b64, public_key_pem=public_key_pem)

    target = Path(dest_skills_repo) / slug
    target.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        z.extractall(target)

    skill_md = target / "SKILL.md"
    if not skill_md.exists():
        # Some zips include a top-level folder; try detect single-root.
        children = [p for p in target.iterdir() if p.is_dir()]
        if len(children) == 1 and (children[0] / "SKILL.md").exists():
            # Move contents up one level.
            root = children[0]
            for p in list(root.iterdir()):
                p.replace(target / p.name)
            try:
                root.rmdir()
            except Exception:
                pass
        if not (target / "SKILL.md").exists():
            raise ValueError("installed skill missing SKILL.md")

    return target

