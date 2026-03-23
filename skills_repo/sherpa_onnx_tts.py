from src.skills.base import PebbleBaseSkill


class SherpaOnnxTtsSkill(PebbleBaseSkill):
    """Sherpa-ONNX Text-to-Speech engine."""

    name = "sherpa-onnx-tts"
    description = "Text-to-Speech: generate speech from text using Sherpa-ONNX."

    def run(self, text: str = "", voice: str = "", output: str = "speech.wav", **kwargs):
        cmd = ["sherpa-onnx-tts", "--text", text, "--output", output]
        if voice:
            cmd.extend(["--voice", voice])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "sherpa-onnx-tts not installed"
        return f"Saved to {output}"
