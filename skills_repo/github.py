from src.skills.base import PebbleBaseSkill


class GithubSkill(PebbleBaseSkill):
    """GitHub operations via gh CLI: issues, PRs, CI runs, code review."""

    name = "github"
    description = "GitHub operations: issues, PRs, CI runs, code review, API queries."

    def run(self, action: str = "", repo: str = "", pr: str = "", issue: str = "", **kwargs):
        cmd = ["gh"]
        if action:
            cmd.append(action)
        if repo:
            cmd.extend(["-R", repo])
        if pr:
            cmd.extend(["--pr", pr])
        if issue:
            cmd.extend(["--issue", issue])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return f"gh error: {r.stderr}"
        return r.stdout[:2000]
