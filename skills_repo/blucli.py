from src.skills.base import PebbleBaseSkill


class BlucliSkill(PebbleBaseSkill):
    """Bluetooth Low Energy operations via blucli."""

    name = "blucli"
    description = "Bluetooth: scan devices, connect, read/write characteristics."

    def run(self, action: str = "", device: str = "", **kwargs):
        cmd = ["blucli"]
        if action:
            cmd.append(action)
        if device:
            cmd.append(device)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "blucli not installed"
        return r.stdout[:2000]
