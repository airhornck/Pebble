from src.skills.base import PebbleBaseSkill


class CanvasSkill(PebbleBaseSkill):
    """Canvas LMS operations: assignments, grades, courses."""

    name = "canvas"
    description = "Canvas LMS: manage assignments, grades, courses, submissions."

    def run(self, action: str = "", course: str = "", assignment: str = "", **kwargs):
        cmd = ["canvas"]
        if action:
            cmd.append(action)
        if course:
            cmd.extend(["--course", course])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "canvas CLI not installed"
        return r.stdout[:2000]
