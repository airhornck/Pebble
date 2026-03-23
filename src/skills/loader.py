# Secure Loader: load skill source as text -> SSG -> compile -> inject SafeContext -> instantiate.
# No direct imports of real system modules are possible within skills.

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Type

from src.sandbox.context import build_safe_context
from src.sandbox.executor import ExecutorFactory
from src.security.ssg import SSGRejection, run_ssg
from src.skills.base import PebbleBaseSkill


def load_skill_from_source(
    source: str,
    path: Optional[Path] = None,
    executor_factory: Optional[ExecutorFactory] = None,
    require_no_secrets: bool = True,
    require_signature: bool = False,
    signature_path: Optional[Path] = None,
    public_key_pem: Optional[bytes] = None,
) -> PebbleBaseSkill:
    """
    Load a skill from source code string.
    1. Run SSG (AST + secret scan + optional signature).
    2. Compile source.
    3. Build globals with SafeContext (no real os/subprocess).
    4. exec(compiled, globals) then find PebbleBaseSkill subclass and instantiate.
    """
    path_str = str(path) if path else None
    run_ssg(
        source,
        path=path_str,
        require_no_secrets=require_no_secrets,
        require_signature=require_signature,
        signature_path=signature_path,
        public_key_pem=public_key_pem,
    )

    ef = executor_factory or ExecutorFactory()
    safe_globals = build_safe_context(ef)
    # Provide PebbleBaseSkill so the module can inherit from it.
    safe_globals["PebbleBaseSkill"] = PebbleBaseSkill
    # Standard builtins (no eval/exec in builtins - they're already blocked by AST).
    safe_globals.setdefault("__builtins__", __builtins__)

    code = compile(source, path_str or "<skill>", "exec")
    exec(code, safe_globals)

    # Find first class that is subclass of PebbleBaseSkill and defined in this module
    skill_class: Optional[Type[PebbleBaseSkill]] = None
    for name, obj in safe_globals.items():
        if (
            isinstance(obj, type)
            and issubclass(obj, PebbleBaseSkill)
            and obj is not PebbleBaseSkill
        ):
            skill_class = obj
            break
    if skill_class is None:
        raise SSGRejection("Skill module must define a class inheriting PebbleBaseSkill", kind="loader")
    return skill_class()


def load_skill_from_file(
    file_path: Path,
    executor_factory: Optional[ExecutorFactory] = None,
    require_no_secrets: bool = True,
    require_signature: bool = False,
    public_key_pem: Optional[bytes] = None,
) -> PebbleBaseSkill:
    """Load skill from file; signature file is file_path + '.sig' if required."""
    source = file_path.read_text(encoding="utf-8")
    sig_path = file_path.with_suffix(file_path.suffix + ".sig") if require_signature else None
    return load_skill_from_source(
        source,
        path=file_path,
        executor_factory=executor_factory,
        require_no_secrets=require_no_secrets,
        require_signature=require_signature,
        signature_path=sig_path,
        public_key_pem=public_key_pem,
    )
