from src.skills.base import PebbleBaseSkill


class SpotifyPlayerSkill(PebbleBaseSkill):
    """Spotify player controls via spotify-cli."""

    name = "spotify-player"
    description = "Spotify: play, pause, skip, search tracks, manage playlists."

    def run(self, action: str = "", query: str = "", **kwargs):
        cmd = ["spotify"]
        if action:
            cmd.append(action)
        if query:
            cmd.extend(["--search", query])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "spotify-cli not installed"
        return r.stdout[:2000]
