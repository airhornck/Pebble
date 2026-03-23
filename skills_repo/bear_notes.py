from src.skills.base import PebbleBaseSkill


class BearNotesSkill(PebbleBaseSkill):
    """Bear Notes integration via bear CLI."""

    name = "bear-notes"
    description = "Bear Notes: create, search, manage notes."

    def run(self, action: str = "", title: str = "", content: str = "", tags: str = "", **kwargs):
        cmd = ["bear"]
        if action:
            cmd.append(action)
        if title:
            cmd.extend(["--title", title])
        if tags:
            cmd.extend(["--tags", tags])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "bear CLI not installed"
        return r.stdout[:2000]
