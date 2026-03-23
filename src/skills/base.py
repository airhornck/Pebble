# Base Skill Class: all skills run with SafeContext (no real os/subprocess).
# Skills must not import os/subprocess/sys/socket/requests; loader injects mocks.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class PebbleBaseSkill(ABC):
    """
    Base class for all Pebble skills. Enforces SafeContext: skills only see
    injected mock modules (os, subprocess, etc.) that delegate to ExecutorFactory.
    """

    # Override in subclass for display name and routing.
    name: str = "base"
    description: str = ""

    @abstractmethod
    def run(self, **kwargs: Any) -> Any:
        """Execute the skill. kwargs are channel-specific (e.g. message, user_id)."""
        ...

    def invoke(self, **kwargs: Any) -> Any:
        """Alias for run; used by router."""
        return self.run(**kwargs)
