from src.skills.base import PebbleBaseSkill


class GoplacesSkill(PebbleBaseSkill):
    """Find and explore places/locations."""

    name = "goplaces"
    description = "Find places: restaurants, shops, attractions, get directions."

    def run(self, query: str = "", location: str = "", **kwargs):
        cmd = ["goplaces"]
        if query:
            cmd.append(query)
        if location:
            cmd.extend(["--near", location])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
