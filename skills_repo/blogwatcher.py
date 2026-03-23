from src.skills.base import PebbleBaseSkill


class BlogwatcherSkill(PebbleBaseSkill):
    """Monitor and search blogs/RSS feeds."""

    name = "blogwatcher"
    description = "Monitor blogs, RSS feeds, and web content changes."

    def run(self, action: str = "", url: str = "", query: str = "", **kwargs):
        cmd = ["blogwatcher"]
        if action:
            cmd.append(action)
        if url:
            cmd.extend(["--url", url])
        if query:
            cmd.extend(["--query", query])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
