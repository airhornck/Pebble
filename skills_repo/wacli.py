from src.skills.base import PebbleBaseSkill


class WacliSkill(PebbleBaseSkill):
    """WhatsApp CLI operations."""

    name = "wacli"
    description = "WhatsApp: send messages, manage chats, WhatsApp Business API."

    def run(self, action: str = "", to: str = "", message: str = "", **kwargs):
        cmd = ["wacli"]
        if action:
            cmd.append(action)
        if to:
            cmd.extend(["--to", to])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
