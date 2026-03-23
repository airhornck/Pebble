"""
Phase 4.1: Port OpenClaw Skills (migration helper).

This script does NOT import vendor/openclaw code. It performs a text transform:
- copies *.py from vendor/openclaw/.../skills into skills_repo/
- wraps/renames entry class to inherit PebbleBaseSkill if needed

Because OpenClaw repo isn't present by default, this script is safe to keep as a helper
and can be executed once the user clones OpenClaw into vendor/openclaw.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor" / "openclaw"
OUT = ROOT / "skills_repo"


def _wrap_skill_source(src: str) -> str:
    """
    Best-effort wrapper:
    - If it already references PebbleBaseSkill, keep.
    - If it defines a class `Skill` or any `class X(`, ensure it inherits PebbleBaseSkill.
    """
    if "PebbleBaseSkill" in src:
        return src

    # Replace first class base list with PebbleBaseSkill (very conservative).
    m = re.search(r"^class\\s+(\\w+)\\s*\\(([^)]*)\\)\\s*:", src, re.MULTILINE)
    if m:
        name = m.group(1)
        return re.sub(
            r"^class\\s+" + re.escape(name) + r\"\\s*\\(([^)]*)\\)\\s*:\",
            f"class {name}(PebbleBaseSkill):",
            src,
            count=1,
            flags=re.MULTILINE,
        )

    # If no class bases, leave unchanged (will fail loader and be skipped).
    return src


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if not VENDOR.exists():
        print(f"vendor openclaw not found: {VENDOR}")
        return 1

    # Heuristic: copy any python file under vendor/openclaw that looks like skills.
    skill_files = list(VENDOR.rglob("*.py"))
    if not skill_files:
        print("no python files found under vendor/openclaw")
        return 1

    copied = 0
    for f in skill_files:
        # Skip obvious non-skill infrastructure; user can refine later.
        if any(p in f.parts for p in ("tests", "__pycache__", "docs")):
            continue
        rel = f.relative_to(VENDOR)
        out_path = OUT / rel.name
        try:
            text = f.read_text(encoding="utf-8")
        except Exception:
            continue
        out_text = _wrap_skill_source(text)
        out_path.write_text(out_text, encoding="utf-8")
        copied += 1

    print(f"migrated {copied} files into {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

