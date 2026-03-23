from src.skills.base import PebbleBaseSkill


class CodingAgentSkill(PebbleBaseSkill):
    """AI coding assistant for code generation and refactoring."""

    name = "coding-agent"
    description = "AI coding assistant: generate code, refactor, explain, review."

    def run(self, action: str = "", language: str = "", prompt: str = "", **kwargs):
        cmd = ["coding-agent"]
        if action:
            cmd.append(action)
        if language:
            cmd.extend(["--lang", language])
        if prompt:
            cmd.extend(["--prompt", prompt])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
