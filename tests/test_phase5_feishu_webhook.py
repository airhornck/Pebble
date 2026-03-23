import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.channels.feishu import FeishuConfig, create_app
from src.memory.vault import Vault


@pytest.fixture
def vault(tmp_path: Path) -> Vault:
    return Vault.from_password(tmp_path / "vault.db", "pw")


def test_feishu_url_verification(vault: Vault):
    app = create_app(vault=vault, cfg=FeishuConfig(verification_token="t"))
    c = TestClient(app)
    r = c.post("/feishu/webhook", json={"type": "url_verification", "challenge": "abc", "token": "t"})
    assert r.status_code == 200
    assert r.json()["challenge"] == "abc"


def test_feishu_event_creates_pending(vault: Vault):
    app = create_app(vault=vault, cfg=FeishuConfig(verification_token=None, pending_tag="pending.feishu"))
    c = TestClient(app)
    event = {
        "event": {
            "sender": {"sender_id": {"open_id": "u1"}},
            "message": {
                "message_id": "m1",
                "message_type": "text",
                "content": json.dumps({"text": "!root echo hi"}),
            },
        }
    }
    r = c.post("/feishu/webhook", json=event)
    assert r.status_code == 200
    obj = r.json()
    assert obj["ok"] is True
    assert "approval_id" in obj
    # Vault should contain pending item
    facts = vault.list_facts(tag="pending.feishu", limit=10)
    assert facts
    pending = json.loads(facts[0])
    assert pending["status"] == "pending"
    assert pending["payload"]["requires_root"] is True
    assert pending["payload"]["feishu_message_id"] == "m1"


def test_feishu_best_effort_reply_card(monkeypatch, vault: Vault):
    calls = {"reply": 0}

    class DummyApi:
        @staticmethod
        def build_markdown_card(text: str):
            return {"schema": "2.0", "body": {"elements": [{"tag": "markdown", "content": text}]}}

        def reply_card(self, *, message_id: str, card: dict, reply_in_thread: bool = False):
            calls["reply"] += 1

    # Patch FeishuApiClient constructor usage inside module
    monkeypatch.setattr("src.channels.feishu.FeishuApiClient", lambda **kw: DummyApi())

    app = create_app(
        vault=vault,
        cfg=FeishuConfig(app_id="a", app_secret="s", verification_token=None, pending_tag="pending.feishu"),
    )
    c = TestClient(app)
    event = {
        "event": {
            "sender": {"sender_id": {"open_id": "u1"}},
            "message": {
                "message_id": "m2",
                "message_type": "text",
                "content": json.dumps({"text": "!root echo hi"}),
            },
        }
    }
    r = c.post("/feishu/webhook", json=event)
    assert r.status_code == 200
    assert calls["reply"] == 1

