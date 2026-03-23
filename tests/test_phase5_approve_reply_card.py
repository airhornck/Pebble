import json
from pathlib import Path

import pytest

from src.channels.approval import create_pending, list_pending
from src.channels.cli import CliApp
from src.memory.vault import Vault
from src.sandbox.executor import ExecResult


@pytest.fixture
def vault(tmp_path: Path) -> Vault:
    return Vault.from_password(tmp_path / "vault.db", "pw")


def test_approve_replies_card_on_uac_cancelled(vault: Vault, monkeypatch):
    # Create a pending approval that includes feishu_message_id.
    approval = create_pending(
        vault,
        tag="pending.feishu",
        channel="feishu",
        user_id="feishu:u1",
        payload={
            "cmd": "cmd.exe",
            "args": ["/c", "echo hi"],
            "requires_root": True,
            "feishu_message_id": "mid-123",
        },
    )

    class DummyApi:
        @staticmethod
        def build_markdown_card(text: str):
            return {"schema": "2.0", "body": {"elements": [{"tag": "markdown", "content": text}]}}

        def __init__(self):
            self.calls = []

        def reply_card(self, *, message_id: str, card: dict, reply_in_thread: bool = False):
            self.calls.append((message_id, card))

    api = DummyApi()

    # Monkeypatch EscalatorClient used inside CliApp by patching ExecutorFactory.execute path:
    class DummyEF:
        def execute(self, args, requires_root=False, **kwargs):
            return ExecResult(returncode=1, stdout="", stderr="你已取消 Windows UAC 提权请求，本次操作未执行。", timed_out=False)

    # Patch ExecutorFactory constructor in module to return our DummyEF
    monkeypatch.setattr("src.channels.cli.ExecutorFactory", lambda **kw: DummyEF())

    # Call approve handler directly.
    app = CliApp(planner=None, vault=vault, pending_tag="pending.feishu", feishu_api=api)  # type: ignore[arg-type]
    app._cmd_approve(approval.approval_id)

    assert api.calls, "should reply a card to feishu"
    message_id, card = api.calls[0]
    assert message_id == "mid-123"
    content = card["body"]["elements"][0]["content"]
    assert "取消" in content or "UAC" in content

    # Pending should no longer appear as pending because we record done status.
    assert not any(x.approval_id == approval.approval_id for x in list_pending(vault, tag="pending.feishu", limit=50))

