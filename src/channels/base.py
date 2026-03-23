from __future__ import annotations

"""
Channel abstraction.

Phase 5 requirements (minimal):
- normalize events from CLI / Feishu
- identity binding: (channel, remote_user_id) -> local profile id
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Protocol


@dataclass
class NormalizedEvent:
    channel: str
    user_id: str
    text: str
    raw: Dict[str, Any]


class IdentityBinder(Protocol):
    def bind(self, *, channel: str, remote_user_id: str) -> str: ...


class SimpleIdentityBinder:
    """
    Minimal identity binding:
    - uses a stable synthetic id: f\"{channel}:{remote_user_id}\"
    Phase 5+ can map to Vault profile records.
    """

    def bind(self, *, channel: str, remote_user_id: str) -> str:
        return f"{channel}:{remote_user_id}"


class Channel(Protocol):
    name: str

    def normalize(self, raw_event: Dict[str, Any], binder: IdentityBinder) -> Optional[NormalizedEvent]: ...

