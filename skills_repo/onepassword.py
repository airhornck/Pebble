from src.skills.base import PebbleBaseSkill


class OnePasswordSkill(PebbleBaseSkill):
    """1Password CLI operations."""

    name = "1password"
    description = "1Password: manage passwords, secrets, vault items."

    def run(self, action: str = "", item: str = "", vault: str = "", **kwargs):
        cmd = ["op"]
        if action:
            cmd.append(action)
        if item:
            cmd.append(item)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "1Password CLI not installed or not signed in"
        return r.stdout[:2000]
