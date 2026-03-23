from src.skills.base import PebbleBaseSkill


class OpenhueSkill(PebbleBaseSkill):
    """Philips Hue smart home control."""

    name = "openhue"
    description = "Philips Hue: control lights, scenes, schedules."

    def run(self, action: str = "", light: str = "", color: str = "", **kwargs):
        cmd = ["openhue"]
        if action:
            cmd.append(action)
        if light:
            cmd.extend(["--light", light])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "openhue not configured"
        return r.stdout[:2000]
