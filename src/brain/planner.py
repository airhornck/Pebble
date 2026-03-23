from __future__ import annotations

"""
Planner: ReAct-style loop (minimal) that can:
- consult Vault for recent facts
- choose a skill and invoke it
- optionally ask Ollama for a decision (if available)
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from src.brain.ollama_client import ChatMessage, OllamaClient
from src.brain.router import route
from src.memory.extractor import extract_facts
from src.memory.vault import Vault
from src.skills.base import PebbleBaseSkill


@dataclass
class PlanResult:
    output: str
    used_skill: Optional[str] = None


class Planner:
    def __init__(
        self,
        *,
        registry: Dict[str, PebbleBaseSkill],
        vault: Optional[Vault] = None,
        ollama: Optional[OllamaClient] = None,
    ) -> None:
        self.registry = registry
        self.vault = vault
        self.ollama = ollama

    def handle(self, message: str, *, user_id: str = "local") -> PlanResult:
        # 1) Save facts (masked) into vault if available
        if self.vault is not None:
            for fact in extract_facts(message):
                self.vault.add_fact(fact.value, tag=fact.tag)

        # 2) Quick route
        decision = route(message, self.registry)
        if decision.skill_name:
            skill = self.registry[decision.skill_name]
            out = skill.invoke(message=message, user_id=user_id)
            return PlanResult(output=str(out), used_skill=decision.skill_name)

        # 3) Optional LLM decision (minimal prompt)
        if self.ollama is not None:
            skills_list = ", ".join(sorted(self.registry.keys()))
            memory = ""
            if self.vault is not None:
                recent = self.vault.list_facts(limit=5)
                if recent:
                    memory = "Recent facts:\\n" + "\\n".join(f"- {x}" for x in recent)

            prompt = (
                "You are Pebble Planner. Choose ONE skill name from the list and "
                "return JSON like {\"skill\": \"name\", \"args\": {}}.\\n"
                f"Skills: {skills_list}\\n"
                f"{memory}\\n"
                f"User message: {message}"
            )
            try:
                content = self.ollama.chat(
                    [ChatMessage(role="user", content=prompt)], temperature=0.2
                )
                import json

                obj = json.loads(content.strip())
                skill_name = obj.get("skill")
                args = obj.get("args", {})
                if skill_name in self.registry and isinstance(args, dict):
                    out = self.registry[skill_name].invoke(**args)
                    return PlanResult(output=str(out), used_skill=str(skill_name))
            except Exception:
                pass

        # 4) Fallback response
        return PlanResult(output="无法确定要调用的技能。请更具体描述，或安装/启用更多技能。", used_skill=None)

