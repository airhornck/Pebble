from src.skills.base import PebbleBaseSkill


class VideoFramesSkill(PebbleBaseSkill):
    """Extract frames from video files."""

    name = "video-frames"
    description = "Extract frames from video, generate sprite sheets."

    def run(self, video: str = "", output: str = "", fps: int = 1, **kwargs):
        cmd = ["video-frames"]
        if video:
            cmd.extend(["--input", video])
        if output:
            cmd.extend(["--output", output])
        if fps:
            cmd.extend(["--fps", str(fps)])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "video-frames not installed"
        return r.stdout[:2000]
