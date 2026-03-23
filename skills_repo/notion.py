from src.skills.base import PebbleBaseSkill


class NotionSkill(PebbleBaseSkill):
    """Notion API for creating and managing pages, databases, and blocks."""

    name = "notion"
    description = "Notion API: create/read/update pages, databases, and blocks."

    def run(self, action: str = "", page_id: str = "", content: str = "", database_id: str = "", **kwargs):
        import os
        api_key = os.environ.get("NOTION_API_KEY", "")
        if not api_key:
            return "NOTION_API_KEY not set. Get from https://notion.so/my-integrations"
        
        cmd = ["notion", action] if action else ["notion", "--help"]
        if page_id:
            cmd.extend(["--page", page_id])
        if database_id:
            cmd.extend(["--database", database_id])
            
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # type: ignore[name-defined]
        return r.stdout or r.stderr
