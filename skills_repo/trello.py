from src.skills.base import PebbleBaseSkill


class TrelloSkill(PebbleBaseSkill):
    """Trello board and card operations."""

    name = "trello"
    description = "Trello: manage boards, lists, cards, labels."

    def run(self, action: str = "", board: str = "", list_name: str = "", card: str = "", **kwargs):
        cmd = ["trello"]
        if action:
            cmd.append(action)
        if board:
            cmd.extend(["--board", board])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        if r.returncode != 0:
            return "trello CLI not installed"
        return r.stdout[:2000]
