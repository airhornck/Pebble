from src.skills.base import PebbleBaseSkill


class XurlSkill(PebbleBaseSkill):
    """X (Twitter) API CLI tool for posting, replying, searching tweets, etc."""

    name = "xurl"
    description = "X (Twitter) API CLI - post tweets, reply, search, read posts, manage followers, send DMs."

    def run(self, action: str = "", query: str = "", text: str = "", **kwargs):
        r = subprocess.run(  # type: ignore[name-defined]
            ["xurl", "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r.returncode != 0:
            return "xurl not installed. Install via: brew install xdevplatform/tap/xurl"
        
        cmd = ["xurl"]
        if action:
            cmd.append(action)
        if query:
            cmd.extend(["--query", query])
        if text:
            cmd.extend(["--text", text])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout or r.stderr
