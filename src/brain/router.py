from __future__ import annotations

"""
Router: intent classification to choose a skill.

Phase 4 minimal:
- keyword-based routing
- fallback to planner for multi-step reasoning
"""

from dataclasses import dataclass
from typing import Dict, Optional

from src.skills.base import PebbleBaseSkill


@dataclass
class RouteDecision:
    skill_name: Optional[str]
    reason: str


def route(message: str, registry: Dict[str, PebbleBaseSkill]) -> RouteDecision:
    msg = message.lower().strip()
    if "echo" in msg and "echo" in registry:
        return RouteDecision(skill_name="echo", reason="keyword echo")
    if ("run" in msg or "exec" in msg) and "run_cmd" in registry:
        return RouteDecision(skill_name="run_cmd", reason="keyword run/exec")
    return RouteDecision(skill_name=None, reason="fallback to planner")

