from src.skills.base import PebbleBaseSkill


class EightctlSkill(PebbleBaseSkill):
    """8x8 VoIP/contact center operations."""

    name = "eightctl"
    description = "8x8: manage calls, contacts, meetings, contact center."

    def run(self, action: str = "", target: str = "", **kwargs):
        cmd = ["8ctl"]
        if action:
            cmd.append(action)
        if target:
            cmd.append(target)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "8ctl not installed"
        return r.stdout[:2000]
