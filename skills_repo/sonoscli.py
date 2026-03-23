from src.skills.base import PebbleBaseSkill


class SonoscliSkill(PebbleBaseSkill):
    """Sonos speaker control CLI."""

    name = "sonoscli"
    description = "Sonos: control speakers, play, pause, groups, equalizer."

    def run(self, action: str = "", speaker: str = "", **kwargs):
        cmd = ["sonos"]
        if action:
            cmd.append(action)
        if speaker:
            cmd.append(speaker)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
