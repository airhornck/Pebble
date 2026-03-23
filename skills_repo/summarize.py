from src.skills.base import PebbleBaseSkill


class SummarizeSkill(PebbleBaseSkill):
    """Summarize URLs, local files, and YouTube links via summarize.sh."""

    name = "summarize"
    description = "Summarize or extract text from URLs, podcasts, and local files."

    def run(self, url: str = "", file_path: str = "", model: str = "google/gemini-3-flash-preview", **kwargs):
        cmd = ["summarize"]
        if url:
            cmd.append(url)
        elif file_path:
            cmd.extend(["--path", file_path])
        else:
            return "Usage: summarize <url> or summarize --path <file>"
        
        cmd.extend(["--model", model])
        
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)  # type: ignore[name-defined]
        if r.returncode != 0:
            return f"summarize error: {r.stderr}"
        return r.stdout[:2000]
