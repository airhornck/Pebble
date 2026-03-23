from src.skills.base import PebbleBaseSkill


class GifgrepSkill(PebbleBaseSkill):
    """Search for GIFs using gifgrep CLI."""

    name = "gifgrep"
    description = "Search and find GIFs from various sources."

    def run(self, query: str = "", **kwargs):
        cmd = ["gifgrep", query] if query else ["gifgrep", "--help"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "gifgrep not installed"
        return r.stdout[:2000]
