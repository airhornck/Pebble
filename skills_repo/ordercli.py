from src.skills.base import PebbleBaseSkill


class OrdercliSkill(PebbleBaseSkill):
    """Order management CLI for various platforms."""

    name = "ordercli"
    description = "Order management: track, manage orders across platforms."

    def run(self, action: str = "", order_id: str = "", **kwargs):
        cmd = ["ordercli"]
        if action:
            cmd.append(action)
        if order_id:
            cmd.append(order_id)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
