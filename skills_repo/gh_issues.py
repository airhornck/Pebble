from src.skills.base import PebbleBaseSkill


class GhIssuesSkill(PebbleBaseSkill):
    """GitHub Issues operations via gh issues CLI."""

    name = "gh-issues"
    description = "GitHub Issues: create, list, view, close, comment on issues."

    def run(self, action: str = "", repo: str = "", number: str = "", title: str = "", body: str = "", **kwargs):
        cmd = ["gh", "issue"]
        if action:
            cmd.append(action)
        if repo:
            cmd.extend(["-R", repo])
        if number:
            cmd.append(number)
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return f"gh error: {r.stderr}"
        return r.stdout[:2000]
