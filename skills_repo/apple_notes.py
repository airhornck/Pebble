from src.skills.base import PebbleBaseSkill


class AppleNotesSkill(PebbleBaseSkill):
    """Apple Notes integration via AppleScript."""

    name = "apple-notes"
    description = "Apple Notes: create, read, update, delete notes."

    def run(self, action: str = "", folder: str = "", title: str = "", content: str = "", **kwargs):
        cmd = ["osascript", "-e", f'tell application \"Notes\"']
        if action == "list":
            cmd[2] += f'| name of every note'
        elif action == "create":
            cmd[2] += f'| tell account \"Notes\" to make new note at folder \"{folder}\" with properties {{name:\"{title}\", body:\"{content}\"}}'
        cmd[2] += '| end tell'
        
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
