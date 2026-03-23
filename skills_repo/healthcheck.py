from src.skills.base import PebbleBaseSkill


class HealthcheckSkill(PebbleBaseSkill):
    """Health check monitoring for services and endpoints."""

    name = "healthcheck"
    description = "Monitor service health, endpoint status, uptime checks."

    def run(self, target: str = "", **kwargs):
        cmd = ["healthcheck", target] if target else ["healthcheck", "--list"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
