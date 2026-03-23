# Skill registry: discover and load skills from repo (Secure Loader only).
# Phase 2: simple directory scan; no direct import of skill files.

from pathlib import Path
from typing import Dict, List, Optional

from src.skills.base import PebbleBaseSkill
from src.skills.loader import load_skill_from_file
from src.sandbox.executor import ExecutorFactory
from src.security.ssg import SSGRejection


def discover_skills(repo_path: Path) -> List[Path]:
    """Return list of .py files in repo_path (non-recursive by default)."""
    if not repo_path.is_dir():
        return []
    return sorted(repo_path.glob("*.py"))


def load_registry(
    repo_path: Path,
    executor_factory: Optional[ExecutorFactory] = None,
    require_no_secrets: bool = True,
    require_signature: bool = False,
    public_key_pem: Optional[bytes] = None,
) -> Dict[str, PebbleBaseSkill]:
    """Load all valid skills from repo; return name -> instance. Skips files that fail SSG."""
    registry: Dict[str, PebbleBaseSkill] = {}
    ef = executor_factory or ExecutorFactory()
    for path in discover_skills(repo_path):
        try:
            skill = load_skill_from_file(
                path,
                executor_factory=ef,
                require_no_secrets=require_no_secrets,
                require_signature=require_signature,
                public_key_pem=public_key_pem,
            )
            registry[skill.name] = skill
        except SSGRejection:
            continue
    return registry
