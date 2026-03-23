from src.skills.base import PebbleBaseSkill


class NanopdfSkill(PebbleBaseSkill):
    """PDF operations: extract text, images, metadata."""

    name = "nano-pdf"
    description = "PDF operations: extract text, images, merge, split."

    def run(self, action: str = "", file: str = "", output: str = "", **kwargs):
        cmd = ["nano-pdf"]
        if action:
            cmd.append(action)
        if file:
            cmd.extend(["--file", file])
        if output:
            cmd.extend(["--output", output])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "nano-pdf not installed"
        return r.stdout[:2000]
