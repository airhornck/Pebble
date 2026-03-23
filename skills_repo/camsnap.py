from src.skills.base import PebbleBaseSkill


class CamsnapSkill(PebbleBaseSkill):
    """Camera/snapshot capture via various sources."""

    name = "camsnap"
    description = "Capture photos from webcam, screen, or network cameras."

    def run(self, source: str = "webcam", output: str = "", **kwargs):
        cmd = ["camsnap"]
        if source:
            cmd.extend(["--source", source])
        if output:
            cmd.extend(["--output", output])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "camsnap not installed"
        return r.stdout[:2000] or r.stderr
