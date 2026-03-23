from src.skills.base import PebbleBaseSkill


class TmuxSkill(PebbleBaseSkill):
    """Tmux terminal multiplexer operations."""

    name = "tmux"
    description = "Tmux: manage sessions, windows, panes, attach/detach."

    def run(self, action: str = "", session: str = "", window: str = "", **kwargs):
        cmd = ["tmux"]
        if action:
            cmd.append(action)
        if session:
            cmd.extend(["-t", session])
        if window:
            cmd.extend(["-n", window])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)  # type: ignore[name-defined]
        return r.stdout or r.stderr
