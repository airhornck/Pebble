from src.skills.base import PebbleBaseSkill


class PeekabooSkill(PebbleBaseSkill):
    """Photo/face recognition and organization."""

    name = "peekaboo"
    description = "Photo recognition: detect faces, organize photos by people."

    def run(self, action: str = "", album: str = "", photo: str = "", **kwargs):
        cmd = ["peekaboo"]
        if action:
            cmd.append(action)
        if album:
            cmd.extend(["--album", album])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
