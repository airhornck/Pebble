from src.skills.base import PebbleBaseSkill


class GeminiSkill(PebbleBaseSkill):
    """Google Gemini AI model access."""

    name = "gemini"
    description = "Google Gemini AI: chat, generate content, vision analysis."

    def run(self, prompt: str = "", model: str = "gemini-pro", image: str = "", **kwargs):
        import os
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            return "GEMINI_API_KEY not set"
        
        cmd = ["gemini"]
        if model:
            cmd.extend(["--model", model])
        if prompt:
            cmd.extend(["--prompt", prompt])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
