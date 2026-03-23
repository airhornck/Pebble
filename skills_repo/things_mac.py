from src.skills.base import PebbleBaseSkill


class ThingsMacSkill(PebbleBaseSkill):
    """Things 3 task manager for macOS."""

    name = "things-mac"
    description = "Things 3: manage todos, projects, deadlines on macOS."

    def run(self, action: str = "", title: str = "", project: str = "", **kwargs):
        cmd = ["things"]
        if action:
            cmd.append(action)
        if title:
            cmd.extend(["--title", title])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
