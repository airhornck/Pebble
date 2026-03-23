from src.skills.base import PebbleBaseSkill


class McporterSkill(PebbleBaseSkill):
    """Minecraft server operations via mcporter."""

    name = "mcporter"
    description = "Minecraft: manage server, players, worlds, plugins."

    def run(self, action: str = "", target: str = "", **kwargs):
        cmd = ["mcporter"]
        if action:
            cmd.append(action)
        if target:
            cmd.append(target)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
