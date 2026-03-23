from src.skills.base import PebbleBaseSkill


class SkillCreatorSkill(PebbleBaseSkill):
    """Create new OpenClaw/Pebble skills from templates."""

    name = "skill-creator"
    description = "Create new skills from templates, scaffold skill structure."

    def run(self, name: str = "", template: str = "basic", **kwargs):
        cmd = ["skill-creator", "--name", name]
        if template:
            cmd.extend(["--template", template])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "skill-creator not installed"
        return r.stdout[:2000]
