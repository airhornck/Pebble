from src.skills.base import PebbleBaseSkill


class ObsidianSkill(PebbleBaseSkill):
    """Obsidian vault operations via obs-cli."""

    name = "obsidian"
    description = "Obsidian vault operations: create notes, search, manage vault."

    def run(self, action: str = "", vault: str = "", path: str = "", content: str = "", **kwargs):
        cmd = ["obs", action] if action else ["obs", "--help"]
        if vault:
            cmd.extend(["--vault", vault])
        if path:
            cmd.extend(["--path", path])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "obs CLI not found. Install from https://obsidian.md"
        return r.stdout[:2000]
