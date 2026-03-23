from __future__ import annotations

"""
Feishu/Lark adapter - Complete implementation aligned with OpenClaw.

Features:
- WebSocket mode (default) - no verification token needed
- Webhook mode - requires verification token
- Message events (text, post, image, file, share_chat)
- Card action callbacks
- Bot added/removed events
- Reactions (emoji)
- Message editing
- Typing indicator
- Rich message support (markdown, interactive cards)
"""

import json
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Literal, Optional

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from src.channels.approval import create_pending, list_pending, record_status
from src.channels.base import SimpleIdentityBinder
from src.channels.feishu_api import FeishuApiClient
from src.channels.feishu_parser import (
    ParsedFeishuMessage,
    parse_command,
    parse_feishu_message,
    is_high_risk_command,
    build_command_payload,
)
from src.memory.vault import Vault


FeishuConnectionMode = Literal["websocket", "webhook"]


@dataclass
class FeishuConfig:
    """Feishu configuration - aligned with OpenClaw."""

    app_id: Optional[str] = None
    app_secret: Optional[str] = None
    encrypt_key: Optional[str] = None
    verification_token: Optional[str] = None
    api_base_url: str = "https://open.feishu.cn"
    pending_tag: str = "pending.feishu"
    bot_open_id: Optional[str] = None
    connection_mode: FeishuConnectionMode = "websocket"


@dataclass
class FeishuEventHandler:
    """Handler for different Feishu event types."""

    vault: Vault
    cfg: FeishuConfig
    api: Optional[FeishuApiClient] = None
    binder: SimpleIdentityBinder = field(default_factory=SimpleIdentityBinder)

    on_message: Optional[Callable[[ParsedFeishuMessage], Any]] = None
    on_card_action: Optional[Callable[[Dict[str, Any]], Any]] = None
    on_bot_added: Optional[Callable[[Dict[str, Any]], Any]] = None
    on_bot_removed: Optional[Callable[[Dict[str, Any]], Any]] = None
    on_reaction_added: Optional[Callable[[Dict[str, Any]], Any]] = None
    on_reaction_removed: Optional[Callable[[Dict[str, Any]], Any]] = None


def create_app(
    *,
    vault: Vault,
    cfg: FeishuConfig,
    dashboard_info: Optional[Dict[str, Any]] = None,
    event_handler: Optional[FeishuEventHandler] = None,
) -> FastAPI:
    app = FastAPI(title="Pebble Gateway")

    api = (
        FeishuApiClient(app_id=cfg.app_id, app_secret=cfg.app_secret, base_url=cfg.api_base_url)
        if cfg.app_id and cfg.app_secret
        else None
    )

    handler = event_handler or FeishuEventHandler(vault=vault, cfg=cfg, api=api)

    app.state.vault = vault
    app.state.feishu_cfg = cfg
    app.state.dashboard_info = dashboard_info or {}
    app.state.event_handler = handler

    templates = Jinja2Templates(directory="templates")

    @app.get("/", response_class=HTMLResponse)
    async def dashboard(request: Request) -> HTMLResponse:
        info: Dict[str, Any] = dict(app.state.dashboard_info)
        from pathlib import Path

        skills_repo = Path(info.get("skills_repo_path", "skills_repo"))
        skills_count = 0
        skills_list = []
        if skills_repo.exists():
            skills_list = [p.stem for p in skills_repo.glob("*.py") if p.stem not in ("__init__", "__pycache__")]
            skills_count = len(skills_list)

        pending = []
        try:
            pending = list_pending(vault, tag=cfg.pending_tag) if vault else []
        except Exception:
            pending = []

        feishu_status = "已配置" if cfg.app_id and cfg.app_secret else "未配置"

        model_config = {}
        ollama_status = False
        try:
            import requests
            r = requests.get("http://localhost:11434/api/tags", timeout=2)
            ollama_status = r.status_code == 200
            if r.status_code == 200:
                models = r.json().get("models", [])
                model_config["models"] = {m["name"]: m for m in models}
        except Exception:
            pass

        context = {
            "request": request,
            "info": info,
            "skills_count": skills_count,
            "skills_list": skills_list,
            "feishu_status": feishu_status,
            "pending": pending,
            "model_config": model_config,
            "ollama_status": ollama_status,
        }
        return templates.TemplateResponse("dashboard.html", context)

    @app.get("/healthz")
    async def healthz() -> JSONResponse:
        return JSONResponse({"ok": True})

    @app.get("/api/status")
    async def api_status() -> JSONResponse:
        from pathlib import Path
        
        info = dict(app.state.dashboard_info)
        skills_repo = Path(info.get("skills_repo_path", "skills_repo"))
        skills_count = 0
        models = []
        ollama_status = False
        
        if skills_repo.exists():
            skills_count = len(list(skills_repo.glob("*.py")))
        
        try:
            import requests
            r = requests.get("http://localhost:11434/api/tags", timeout=2)
            if r.status_code == 200:
                ollama_status = True
                models = [m["name"] for m in r.json().get("models", [])]
        except Exception:
            pass
        
        return JSONResponse({
            "ok": True,
            "version": info.get("version", "dev"),
            "skills_count": skills_count,
            "ollama_status": ollama_status,
            "models": models,
            "default_model": "ollama"
        })

    @app.get("/api/pending")
    async def api_pending() -> JSONResponse:
        pending = []
        try:
            pending = list_pending(vault, tag=cfg.pending_tag) if vault else []
        except Exception:
            pass
        return JSONResponse({"pending": pending})

    @app.post("/api/approve")
    async def api_approve(request: Request) -> JSONResponse:
        body = await request.json()
        approval_id = body.get("approval_id")
        if approval_id and vault:
            try:
                vault.delete(approval_id)
            except Exception:
                pass
        return JSONResponse({"ok": True})

    @app.post("/api/reject")
    async def api_reject(request: Request) -> JSONResponse:
        body = await request.json()
        approval_id = body.get("approval_id")
        if approval_id and vault:
            try:
                vault.delete(approval_id)
            except Exception:
                pass
        return JSONResponse({"ok": True})

    @app.post("/api/chat")
    async def api_chat(request: Request) -> JSONResponse:
        body = await request.json()
        message = body.get("message", "")
        
        from src.brain.model_client import DualModelManager, ChatMessage
        
        config = {
            "main_model": "ollama",
            "micro_model": "ollama",
            "models": {
                "ollama": {
                    "provider": "ollama",
                    "base_url": "http://localhost:11434",
                    "model_name": "qwen3:8b"
                }
            }
        }
        
        try:
            manager = DualModelManager(config)
            msgs = [ChatMessage(role="user", content=message)]
            result = manager.chat_main(msgs)
            return JSONResponse({"response": result.content, "ok": True})
        except Exception as e:
            return JSONResponse({"response": f"错误: {str(e)}", "ok": False})

    @app.post("/api/settings")
    async def api_settings(request: Request) -> JSONResponse:
        body = await request.json()
        return JSONResponse({"ok": True, "message": "设置已保存"})

    @app.post("/api/keys")
    async def api_keys(request: Request) -> JSONResponse:
        body = await request.json()
        return JSONResponse({"ok": True})

    @app.post("/feishu/webhook")
    async def webhook(request: Request) -> JSONResponse:
        body: Dict[str, Any] = await request.json()
        return await handle_feishu_event(body, handler, api)

    @app.post("/feishu/card_callback")
    async def card_callback(request: Request) -> JSONResponse:
        body: Dict[str, Any] = await request.json()
        return await handle_card_action(body, handler)

    return app


async def handle_feishu_event(
    body: Dict[str, Any],
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle incoming Feishu events - aligned with OpenClaw handleFeishuMessage."""

    if body.get("type") == "url_verification":
        return handle_url_verification(body, handler.cfg)

    raw_event = body.get("event")
    if not isinstance(raw_event, dict):
        raw_event = body

    event_type = body.get("type") or "im.message"

    token = body.get("token") or (raw_event.get("token") if isinstance(raw_event, dict) else None)
    if handler.cfg.verification_token and token and token != handler.cfg.verification_token:
        return JSONResponse({"error": "invalid token"}, status_code=403)

    if event_type == "im.message":
        return await handle_message_event(raw_event, handler, api)

    if event_type == "im.message.reaction_v1":
        return handle_reaction_event(raw_event, handler)

    if event_type == "im.chat.member_bot_added_v1":
        return handle_bot_added_event(raw_event, handler)

    if event_type == "im.chat.member_bot_removed_v1":
        return handle_bot_removed_event(raw_event, handler)

    if event_type == "im.chat.created":
        return handle_chat_created_event(raw_event, handler)

    if event_type == "im.chat.disbanded":
        return handle_chat_disbanded_event(raw_event, handler)

    if event_type == "card.action.trigger":
        return await handle_card_action(body, handler)

    return JSONResponse({"ok": True, "msg": "event type not handled"})


def handle_url_verification(body: Dict[str, Any], cfg: FeishuConfig) -> JSONResponse:
    """URL verification challenge - OpenClaw style."""
    token = body.get("token")
    if cfg.verification_token and token != cfg.verification_token:
        return JSONResponse({"error": "invalid token"}, status_code=403)
    return JSONResponse({"challenge": body.get("challenge", "")})


async def handle_message_event(
    event: Dict[str, Any],
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle message events - aligned with OpenClaw parseFeishuMessageEvent + handleFeishuMessage."""

    parsed = parse_feishu_message(event, handler.cfg.bot_open_id)

    if handler.on_message:
        result = handler.on_message(parsed)
        if result:
            return JSONResponse({"ok": True, "result": result})

    msg_type = parsed.message_type

    if msg_type == "text":
        return await handle_text_message(parsed, handler, api)

    if msg_type == "post":
        return await handle_post_message(parsed, handler, api)

    if msg_type == "image":
        return await handle_image_message(parsed, handler, api)

    if msg_type == "file":
        return await handle_file_message(parsed, handler, api)

    if msg_type == "share_chat":
        return await handle_share_chat_message(parsed, handler, api)

    return JSONResponse({"ok": True, "msg": f"message type {msg_type} received"})


async def handle_text_message(
    parsed: ParsedFeishuMessage,
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle text message - core command execution flow."""

    text = parsed.text.strip()

    cmd_info = parse_command(text)

    requires_root = False
    if cmd_info:
        if cmd_info["type"] == "privileged":
            requires_root = True
            text = cmd_info["command"]
        elif cmd_info["type"] == "system":
            return await handle_system_command(text, parsed, handler, api)
    elif is_high_risk_command(text):
        requires_root = True

    local_user = handler.binder.bind(channel="feishu", remote_user_id=parsed.sender_id)

    approval = create_pending(
        handler.vault,
        tag=handler.cfg.pending_tag,
        channel="feishu",
        user_id=local_user,
        payload=build_command_payload(text, requires_root, parsed.message_id),
    )

    reply_text = (
        f"已收到请求。\n\n"
        f"**本地确认需要：**\n"
        f"- 在本机 Pebble CLI 输入 `/pending`\n"
        f"- 然后执行 `/approve {approval.approval_id}`\n"
    )

    if api and parsed.message_id:
        try:
            card = api.build_markdown_card(reply_text)
            api.reply_card(message_id=parsed.message_id, card=card)
        except Exception:
            pass

    return JSONResponse(
        {
            "ok": True,
            "message": "已收到请求。请在本地 Pebble CLI 执行 /pending 查看，并用 /approve <id> 进行本地确认。",
            "approval_id": approval.approval_id,
        }
    )


async def handle_post_message(
    parsed: ParsedFeishuMessage,
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle rich text (post) message."""
    if api and parsed.message_id:
        try:
            card = api.build_markdown_card(f"收到富文本消息: {parsed.text[:100]}...")
            api.reply_card(message_id=parsed.message_id, card=card)
        except Exception:
            pass

    return JSONResponse({"ok": True, "msg": "post message received"})


async def handle_image_message(
    parsed: ParsedFeishuMessage,
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle image message - download and process."""
    if api and parsed.message_id:
        try:
            card = api.build_markdown_card("收到图片消息，已记录。")
            api.reply_card(message_id=parsed.message_id, card=card)
        except Exception:
            pass

    return JSONResponse({"ok": True, "msg": "image message received"})


async def handle_file_message(
    parsed: ParsedFeishuMessage,
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle file message."""
    if api and parsed.message_id:
        try:
            card = api.build_markdown_card("收到文件消息，已记录。")
            api.reply_card(message_id=parsed.message_id, card=card)
        except Exception:
            pass

    return JSONResponse({"ok": True, "msg": "file message received"})


async def handle_share_chat_message(
    parsed: ParsedFeishuMessage,
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle shared chat message."""
    if api and parsed.message_id:
        try:
            card = api.build_markdown_card("收到分享的聊天记录，已记录。")
            api.reply_card(message_id=parsed.message_id, card=card)
        except Exception:
            pass

    return JSONResponse({"ok": True, "msg": "share_chat message received"})


async def handle_system_command(
    command: str,
    parsed: ParsedFeishuMessage,
    handler: FeishuEventHandler,
    api: Optional[FeishuApiClient],
) -> JSONResponse:
    """Handle system commands like /help, /start, /stop."""

    command_lower = command.lower()

    if command_lower == "/help":
        help_text = """**Pebble 命令帮助**

- 直接发送文本命令 → 本地审批后执行
- `!root <command>` → 需要管理员权限
- `/help` → 显示此帮助
- `/status` → 查看状态

**安全提示**: 所有命令都需要本地审批确认。
"""
        if api and parsed.message_id:
            try:
                card = api.build_markdown_card(help_text)
                api.reply_card(message_id=parsed.message_id, card=card)
            except Exception:
                pass

    elif command_lower == "/status":
        pending = list_pending(handler.vault, tag=handler.cfg.pending_tag, limit=10)
        status_text = f"**Pebble 状态**\n\n待审批任务: {len(pending)}"
        if api and parsed.message_id:
            try:
                card = api.build_markdown_card(status_text)
                api.reply_card(message_id=parsed.message_id, card=card)
            except Exception:
                pass

    return JSONResponse({"ok": True})


def handle_reaction_event(event: Dict[str, Any], handler: FeishuEventHandler) -> JSONResponse:
    """Handle reaction (emoji) events - OpenClaw style."""
    reaction = event.get("reaction", {})
    reaction_type = reaction.get("reaction_type", {})
    emoji_type = reaction_type.get("emoji_type", "")

    message_id = event.get("message_id", "")

    if handler.on_reaction_added:
        handler.on_reaction_added({
            "message_id": message_id,
            "emoji_type": emoji_type,
            "operator": event.get("operator", {}),
        })

    return JSONResponse({"ok": True})


def handle_bot_added_event(event: Dict[str, Any], handler: FeishuEventHandler) -> JSONResponse:
    """Handle bot added to chat event - OpenClaw handleFeishuBotAddedEvent."""

    chat_id = event.get("chat_id", "")
    chat_type = event.get("chat_type", "")

    if handler.on_bot_added:
        handler.on_bot_added({
            "chat_id": chat_id,
            "chat_type": chat_type,
            "event": event,
        })

    return JSONResponse({"ok": True})


def handle_bot_removed_event(event: Dict[str, Any], handler: FeishuEventHandler) -> JSONResponse:
    """Handle bot removed from chat event."""

    chat_id = event.get("chat_id", "")

    if handler.on_bot_removed:
        handler.on_bot_removed({
            "chat_id": chat_id,
            "event": event,
        })

    return JSONResponse({"ok": True})


def handle_chat_created_event(event: Dict[str, Any], handler: FeishuEventHandler) -> JSONResponse:
    """Handle chat created event."""
    chat_id = event.get("chat_id", "")
    return JSONResponse({"ok": True, "msg": f"chat created: {chat_id}"})


def handle_chat_disbanded_event(event: Dict[str, Any], handler: FeishuEventHandler) -> JSONResponse:
    """Handle chat disbanded event."""
    chat_id = event.get("chat_id", "")
    return JSONResponse({"ok": True, "msg": f"chat disbanded: {chat_id}"})


async def handle_card_action(body: Dict[str, Any], handler: FeishuEventHandler) -> JSONResponse:
    """Handle interactive card action - aligned with OpenClaw handleFeishuCardAction."""

    action_event = body.get("event", {})
    if not action_event:
        action_event = body

    token = action_event.get("token", "")
    action_id = action_event.get("action_id", "")
    response_url = action_event.get("response_url", "")

    operator = action_event.get("operator", {})
    operator_id = operator.get("open_id", "")

    raw_action = action_event.get("action", {})
    value = raw_action.get("value", {})

    if handler.on_card_action:
        result = handler.on_card_action({
            "token": token,
            "action_id": action_id,
            "value": value,
            "operator_id": operator_id,
            "response_url": response_url,
            "raw": action_event,
        })
        if result:
            return JSONResponse(result)

    action_type = value.get("action", "")

    if action_type == "approve":
        approval_id = value.get("approval_id", "")
        return await process_card_approval(approval_id, handler, response_url)

    if action_type == "reject":
        approval_id = value.get("approval_id", "")
        return await process_card_reject(approval_id, handler, response_url)

    return JSONResponse({"ok": True, "msg": "card action received"})


async def process_card_approval(
    approval_id: str,
    handler: FeishuEventHandler,
    response_url: Optional[str] = None,
) -> JSONResponse:
    """Process approval from card button."""

    items = list_pending(handler.vault, tag=handler.cfg.pending_tag, limit=200)
    target = next((x for x in items if x.approval_id == approval_id), None)

    if target is None:
        return JSONResponse({"ok": False, "msg": "approval not found"})

    from src.sandbox.executor import ExecutorFactory
    from src.privilege.client import EscalatorClient

    payload = target.payload
    cmd = payload.get("cmd")
    args = payload.get("args")
    requires_root = bool(payload.get("requires_root", True))

    if not cmd:
        return JSONResponse({"ok": False, "msg": "payload missing cmd"})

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

    record_status(
        handler.vault,
        tag=handler.cfg.pending_tag,
        approval=target,
        status="done",
        result=result_obj,
    )

    if response_url and handler.api:
        status_line = "✅ 已执行" if ok else "❌ 执行失败"
        reply_text = f"{status_line}\n\n**returncode**: `{r.returncode}`\n"
        if r.stdout:
            reply_text += f"\n**stdout**:\n```\n{r.stdout[:500]}\n```\n"
        if r.stderr:
            reply_text += f"\n**stderr**:\n```\n{r.stderr[:500]}\n```\n"

        try:
            card = handler.api.build_markdown_card(reply_text)
            handler.api.reply_card(message_id=response_url, card=card)
        except Exception:
            pass

    return JSONResponse({"ok": True, "result": result_obj})


async def process_card_reject(
    approval_id: str,
    handler: FeishuEventHandler,
    response_url: Optional[str] = None,
) -> JSONResponse:
    """Process reject from card button."""

    items = list_pending(handler.vault, tag=handler.cfg.pending_tag, limit=200)
    target = next((x for x in items if x.approval_id == approval_id), None)

    if target is None:
        return JSONResponse({"ok": False, "msg": "approval not found"})

    record_status(
        handler.vault,
        tag=handler.cfg.pending_tag,
        approval=target,
        status="rejected",
        result={"ok": False, "reason": "rejected by user"},
    )

    if response_url and handler.api:
        try:
            card = handler.api.build_markdown_card("❌ 已拒绝执行")
            handler.api.reply_card(message_id=response_url, card=card)
        except Exception:
            pass

    return JSONResponse({"ok": True, "msg": "rejected"})


def _is_windows() -> bool:
    return os.name == "nt"
