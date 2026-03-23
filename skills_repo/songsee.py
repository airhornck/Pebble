from src.skills.base import PebbleBaseSkill


class SongseeSkill(PebbleBaseSkill):
    """Music/shazam-like song recognition."""

    name = "songsee"
    description = "Recognize songs: identify music from audio input."

    def run(self, source: str = "microphone", **kwargs):
        cmd = ["songsee"]
        if source:
            cmd.extend(["--source", source])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
