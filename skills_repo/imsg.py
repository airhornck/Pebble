from src.skills.base import PebbleBaseSkill


class ImsgSkill(PebbleBaseSkill):
    """iMessage via CLI (macOS)."""

    name = "imsg"
    description = "iMessage: send messages, manage chats on macOS."

    def run(self, recipient: str = "", message: str = "", **kwargs):
        if not recipient:
            return "recipient required"
        cmd = ["osascript", "-e", f'tell application "Messages" to send "{message}" to buddy "{recipient}"']
        
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout or r.stderr
