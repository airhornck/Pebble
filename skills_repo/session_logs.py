from src.skills.base import PebbleBaseSkill


class SessionLogsSkill(PebbleBaseSkill):
    """Search and manage session logs."""

    name = "session-logs"
    description = "Search and retrieve session logs, terminal recordings."

    def run(self, query: str = "", session: str = "", limit: int = 10, **kwargs):
        cmd = ["session-logs", "--search", query] if query else ["session-logs", "--list"]
        if session:
            cmd.extend(["--session", session])
        cmd.extend(["--limit", str(limit)])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
