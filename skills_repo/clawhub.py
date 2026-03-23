from src.skills.base import PebbleBaseSkill


class ClawhubSkill(PebbleBaseSkill):
    """ClawHub skill marketplace: discover and install skills."""

    name = "clawhub"
    description = "ClawHub: discover, install, update skills from marketplace."

    def run(self, action: str = "", skill: str = "", **kwargs):
        cmd = ["clawhub"]
        if action:
            cmd.append(action)
        if skill:
            cmd.append(skill)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "clawhub not installed"
        return r.stdout[:2000]
