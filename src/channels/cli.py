from __future__ import annotations

"""
CLI channel (Phase 5 minimal):
- interactive chat loop via Planner
- local approval commands:
  - /pending : list pending approvals
  - /approve <id> : approve and execute

Rich TUI polish can be added later; for now keep minimal and reliable.
"""

import json
from dataclasses import dataclass
from typing import Dict, Optional

from src.brain.planner import Planner
from src.channels.approval import list_pending, record_status
from src.channels.feishu_api import FeishuApiClient
from src.memory.vault import Vault
from src.privilege.client import EscalatorClient
from src.sandbox.executor import ExecutorFactory


def _build_result_card_markdown(approval_id: str, ok: bool, r) -> str:
    status_line = "✅ 已执行" if ok else "❌ 执行失败"
    stderr = (r.stderr or "").strip()
    stdout = (r.stdout or "").strip()
    return (
        f"{status_line}\n\n"
        f"**approval_id**: `{approval_id}`\n"
        f"**returncode**: `{r.returncode}`\n"
        f"**timed_out**: `{r.timed_out}`\n\n"
        + (f"**stderr**:\n```\n{stderr}\n```\n\n" if stderr else "")
        + (f"**stdout**:\n```\n{stdout[:1500]}\n```\n" if stdout else "")
    )


@dataclass
class CliApp:
    planner: Planner
    vault: Optional[Vault]
    pending_tag: str
    feishu_api: Optional[FeishuApiClient] = None

    def run(self) -> None:
        print("Pebble CLI ready. /pending, /approve <id>, /quit")
        while True:
            msg = input("> ").strip()
            if not msg:
                continue
            if msg.lower() in ("/quit", "/exit", "quit", "exit"):
                return
            if msg.startswith("/pending"):
                self._cmd_pending()
                continue
            if msg.startswith("/approve "):
                approval_id = msg.split(" ", 1)[1].strip()
                self._cmd_approve(approval_id)
                continue

            res = self.planner.handle(msg, user_id="local")
            print(res.output)

    def _cmd_pending(self) -> None:
        if self.vault is None:
            print("Vault 未启用，无法存储/查看待审批任务。请设置 PEBBLE_VAULT_PASSWORD。")
            return
        items = list_pending(self.vault, tag=self.pending_tag)
        if not items:
            print("无待审批任务。")
            return
        for it in items:
            print(f"- {it.approval_id} from {it.channel}/{it.user_id} payload={it.payload}")

    def _cmd_approve(self, approval_id: str) -> None:
        if self.vault is None:
            print("Vault 未启用，无法审批。")
            return
        items = list_pending(self.vault, tag=self.pending_tag, limit=200)
        target = next((x for x in items if x.approval_id == approval_id), None)
        if target is None:
            print("未找到该 approval id。")
            return

        # Minimal: execute payload as command using ExecutorFactory with escalator.
        payload = target.payload
        cmd = payload.get("cmd")
        args = payload.get("args")
        requires_root = bool(payload.get("requires_root", True))
        if not cmd:
            print("待审批 payload 缺少 cmd。")
            return
        if isinstance(args, list):
            argv = [cmd, *[str(x) for x in args]]
        else:
            argv = str(cmd)

        ef = ExecutorFactory(escalator=EscalatorClient())
        r = ef.execute(argv, requires_root=requires_root)
        ok = r.returncode == 0 and not r.timed_out
        result_obj = {
            "ok": ok,
            "returncode": r.returncode,
            "timed_out": r.timed_out,
            "stdout": r.stdout,
            "stderr": r.stderr,
        }

        # Record status so the same approval_id won't show as pending again.
        record_status(
            self.vault,
            tag=self.pending_tag,
            approval=target,
            status="done",
            result=result_obj,
        )

        # If this came from Feishu, auto reply with a result card (best-effort).
        feishu_message_id = payload.get("feishu_message_id")
        if self.feishu_api and feishu_message_id:
            try:
                md = _build_result_card_markdown(approval_id, ok, r)
                card = self.feishu_api.build_markdown_card(md)
                self.feishu_api.reply_card(message_id=str(feishu_message_id), card=card)
            except Exception:
                pass

        print(json.dumps(result_obj, ensure_ascii=False))

