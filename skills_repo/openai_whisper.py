from src.skills.base import PebbleBaseSkill


class OpenaiWhisperSkill(PebbleBaseSkill):
    """OpenAI Whisper audio transcription."""

    name = "openai-whisper"
    description = "Transcribe audio using OpenAI Whisper."

    def run(self, audio_file: str = "", model: str = "whisper-1", **kwargs):
        import os
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            return "OPENAI_API_KEY not set"
        
        cmd = ["whisper", "--model", model]
        if audio_file:
            cmd.append(audio_file)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)  # type: ignore[name-defined]
        if r.returncode != 0:
            return f"whisper error: {r.stderr}"
        return r.stdout[:2000]
