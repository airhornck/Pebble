from src.skills.base import PebbleBaseSkill


class VoiceCallSkill(PebbleBaseSkill):
    """Voice calling / VoIP operations."""

    name = "voice-call"
    description = "Voice calls: make/receive calls via VoIP providers."

    def run(self, action: str = "", to: str = "", **kwargs):
        cmd = ["voice-call"]
        if action:
            cmd.append(action)
        if to:
            cmd.append(to)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
