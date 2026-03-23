from src.skills.base import PebbleBaseSkill


class GogSkill(PebbleBaseSkill):
    """Goodreads on Goodreads (GoG) book operations."""

    name = "gog"
    description = "Goodreads: search books, get recommendations, manage reading list."

    def run(self, action: str = "", query: str = "", **kwargs):
        cmd = ["gog"]
        if action:
            cmd.append(action)
        if query:
            cmd.append(query)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
