from src.skills.base import PebbleBaseSkill


class OracleSkill(PebbleBaseSkill):
    """Oracle Cloud infrastructure operations."""

    name = "oracle"
    description = "Oracle Cloud: manage compute, storage, databases, OCI."

    def run(self, action: str = "", resource: str = "", **kwargs):
        cmd = ["oci"]
        if action:
            cmd.append(action)
        if resource:
            cmd.append(resource)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "OCI CLI not installed"
        return r.stdout[:2000]
