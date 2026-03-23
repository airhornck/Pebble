from src.skills.base import PebbleBaseSkill


class BluebubblesSkill(PebbleBaseSkill):
    """BlueBubbles iMessage server operations."""

    name = "bluebubbles"
    description = "iMessage via BlueBubbles: send, receive, manage messages."

    def run(self, action: str = "", recipient: str = "", message: str = "", **kwargs):
        cmd = ["bluebubbles"]
        if action:
            cmd.append(action)
        if recipient:
            cmd.extend(["--to", recipient])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "bluebubbles not configured"
        return r.stdout[:2000]
