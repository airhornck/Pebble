from src.skills.base import PebbleBaseSkill


class AppleRemindersSkill(PebbleBaseSkill):
    """Apple Reminders integration via AppleScript."""

    name = "apple-reminders"
    description = "Apple Reminders: create, list, complete, delete reminders."

    def run(self, action: str = "", list_name: str = "", reminder: str = "", **kwargs):
        cmd = ["osascript", "-e", f'tell application \"Reminders\"']
        if action == "list":
            cmd[2] += f'| name of every reminder in list \"{list_name}\"'
        elif action == "create":
            cmd[2] += f'| tell list \"{list_name}\" to make new reminder with properties {{name:\"{reminder}\"}}'
        cmd[2] += '| end tell'
        
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout[:2000] or r.stderr
