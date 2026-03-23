from src.skills.base import PebbleBaseSkill


class SagSkill(PebbleBaseSkill):
    """SAG (Screen Actors Guild) related operations."""

    name = "sag"
    description = "SAG operations (placeholder for custom integrations)."

    def run(self, action: str = "", **kwargs):
        cmd = ["sag"]
        if action:
            cmd.append(action)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
