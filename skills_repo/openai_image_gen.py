from src.skills.base import PebbleBaseSkill


class OpenaiImageGenSkill(PebbleBaseSkill):
    """OpenAI DALL-E image generation."""

    name = "openai-image-gen"
    description = "Generate images using OpenAI DALL-E."

    def run(self, prompt: str = "", size: str = "1024x1024", n: int = 1, **kwargs):
        import os
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            return "OPENAI_API_KEY not set"
        
        cmd = ["dalle"]
        if prompt:
            cmd.extend(["--prompt", prompt])
        cmd.extend(["--size", size, "--n", str(n)])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        if r.returncode != 0:
            return f"dalle error: {r.stderr}"
        return r.stdout[:2000]
