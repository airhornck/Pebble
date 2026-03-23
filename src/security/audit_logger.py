# Immutable audit logs for security events (SSG rejections, privilege use).
# Phase 2: append-only file stub; Phase 4+ can integrate with Vault.

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

_AUDIT_PATH: Optional[Path] = None


def set_audit_path(path: Path) -> None:
    global _AUDIT_PATH
    _AUDIT_PATH = path


def audit(event: str, details: Optional[Dict[str, Any]] = None) -> None:
    """Append a single audit event (append-only; no deletion)."""
    if _AUDIT_PATH is None:
        return
    _AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "details": details or {},
    }
    with open(_AUDIT_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
