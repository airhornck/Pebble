from __future__ import annotations

"""
Hybrid Auth flow support: remote trigger -> local approval -> execution.

Phase 5 minimal:
- pending approvals are stored in Vault facts table (encrypted at rest)
- CLI lists and approves by id
"""

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from src.memory.vault import Vault


@dataclass
class PendingApproval:
    approval_id: str
    channel: str
    user_id: str
    requested_at: float
    payload: Dict[str, Any]
    status: str = "pending"  # pending/approved/rejected/done


def create_pending(vault: Vault, *, tag: str, channel: str, user_id: str, payload: Dict[str, Any]) -> PendingApproval:
    approval = PendingApproval(
        approval_id=str(uuid.uuid4()),
        channel=channel,
        user_id=user_id,
        requested_at=time.time(),
        payload=payload,
        status="pending",
    )
    vault.add_fact(json.dumps(approval.__dict__, ensure_ascii=False), tag=tag)
    return approval


def list_pending(vault: Vault, *, tag: str, limit: int = 50) -> List[PendingApproval]:
    # vault.list_facts returns newest-first (DESC). We keep only the newest state per approval_id.
    items: List[PendingApproval] = []
    seen: set[str] = set()
    for s in vault.list_facts(tag=tag, limit=limit):
        try:
            obj = json.loads(s)
            approval_id = obj.get("approval_id")
            if not approval_id or not isinstance(approval_id, str):
                continue
            if approval_id in seen:
                continue
            seen.add(approval_id)
            if obj.get("status") == "pending":
                items.append(PendingApproval(**obj))
        except Exception:
            continue
    return items


def record_status(
    vault: Vault,
    *,
    tag: str,
    approval: PendingApproval,
    status: str,
    result: Optional[Dict[str, Any]] = None,
) -> None:
    obj = dict(approval.__dict__)
    obj["status"] = status
    if result is not None:
        obj["result"] = result
    vault.add_fact(json.dumps(obj, ensure_ascii=False), tag=tag)

