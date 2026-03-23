from src.skills.base import PebbleBaseSkill


class SlackSkill(PebbleBaseSkill):
    """Slack operations via Slack CLI."""

    name = "slack"
    description = "Slack: send messages, list channels, manage workspace."

    def run(self, action: str = "", channel: str = "", message: str = "", **kwargs):
        cmd = ["slack"]
        if action:
            cmd.append(action)
        if channel:
            cmd.extend(["--channel", channel])
        if message:
            cmd.extend(["--text", message])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "slack CLI not installed"
        return r.stdout[:2000]
