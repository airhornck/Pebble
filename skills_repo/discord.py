from src.skills.base import PebbleBaseSkill


class DiscordSkill(PebbleBaseSkill):
    """Discord operations via Discord CLI."""

    name = "discord"
    description = "Discord: send messages, manage channels, webhooks."

    def run(self, action: str = "", channel: str = "", message: str = "", **kwargs):
        cmd = ["discord"]
        if action:
            cmd.append(action)
        if channel:
            cmd.extend(["--channel", channel])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "discord CLI not installed"
        return r.stdout[:2000]
