from src.skills.base import PebbleBaseSkill


class HimalayaSkill(PebbleBaseSkill):
    """Email CLI for Gmail and other providers."""

    name = "himalaya"
    description = "Email: send, read, manage emails via CLI (Gmail, IMAP)."

    def run(self, action: str = "", to: str = "", subject: str = "", body: str = "", **kwargs):
        cmd = ["himalaya", "envelope", "send"] if action == "send" else ["himalaya", "list"]
        if action == "send":
            if to:
                cmd.extend(["--to", to])
            if subject:
                cmd.extend(["--subject", subject])
                
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "himalaya not installed or not configured"
        return r.stdout[:2000]
