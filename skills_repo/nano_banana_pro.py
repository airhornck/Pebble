from src.skills.base import PebbleBaseSkill


class NanobananaProSkill(PebbleBaseSkill):
    """AI-powered banana (custom AI tool)."""

    name = "nano-banana-pro"
    description = "nano-banana-pro: custom AI operations."

    def run(self, action: str = "", prompt: str = "", **kwargs):
        cmd = ["nano-banana-pro"]
        if action:
            cmd.append(action)
        if prompt:
            cmd.extend(["--prompt", prompt])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
