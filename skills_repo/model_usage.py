from src.skills.base import PebbleBaseSkill


class ModelUsageSkill(PebbleBaseSkill):
    """Track and analyze AI model usage/costs."""

    name = "model-usage"
    description = "AI model usage: track costs, tokens, requests across providers."

    def run(self, period: str = "week", provider: str = "", **kwargs):
        cmd = ["model-usage", "--period", period]
        if provider:
            cmd.extend(["--provider", provider])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
