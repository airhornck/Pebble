from __future__ import annotations

"""
Enhanced Feishu message parsing - closer to OpenClaw feature set.

Features:
- @机器人检测
- 群聊/私聊识别
- 消息类型解析
- 命令解析
- 合并转发处理
"""

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class ParsedFeishuMessage:
    """Parsed message structure similar to OpenClaw."""

    message_id: str
    message_type: str
    content: str
    text: str
    sender_id: str
    sender_id_type: str
    chat_id: Optional[str]
    is_group: bool
    is_mentioned_bot: bool
    raw: Dict[str, Any]


BOT_MENTION_PATTERNS = [
    re.compile(r"@_all_"),  # @everyone
    re.compile(r"@tl_.*?"),  # @bot
]


def parse_feishu_message(event: Dict[str, Any], bot_open_id: Optional[str] = None) -> ParsedFeishuMessage:
    """
    Parse Feishu message event, similar to OpenClaw's parseFeishuMessageEvent.
    """
    msg = event.get("message", {})
    sender = event.get("sender", {})

    message_id = msg.get("message_id", "")
    message_type = msg.get("message_type", "text")

    raw_content = msg.get("content", "")
    content = raw_content

    if isinstance(raw_content, str) and raw_content.startswith("{"):
        try:
            content_obj = json.loads(raw_content)
            content = content_obj
        except Exception:
            pass

    text = extract_text_from_content(content, message_type)

    sender_id = ""
    sender_id_type = "open_id"
    if isinstance(sender.get("sender_id"), dict):
        sender_id = sender.get("sender_id", {}).get("open_id", "")
        sender_id_type = "open_id"
    elif sender.get("sender_id"):
        sender_id = str(sender.get("sender_id"))

    chat_id = event.get("chat_id") or (content.get("chat_id") if isinstance(content, dict) else None)
    is_group = bool(chat_id and chat_id.startswith("oc_"))

    is_mentioned_bot = check_bot_mentioned(text, bot_open_id)

    return ParsedFeishuMessage(
        message_id=message_id,
        message_type=message_type,
        content=raw_content,
        text=text,
        sender_id=sender_id,
        sender_id_type=sender_id_type,
        chat_id=chat_id,
        is_group=is_group,
        is_mentioned_bot=is_mentioned_bot,
        raw=event,
    )


def extract_text_from_content(content: Any, message_type: str) -> str:
    """Extract plain text from message content."""
    if message_type == "text":
        if isinstance(content, str):
            return content
        if isinstance(content, dict):
            return content.get("text", "")
    elif message_type == "post":
        if isinstance(content, dict):
            zh_cn = content.get("zh_cn", {})
            elements = zh_cn.get("content", [])
            return extract_text_from_post_elements(elements)
    elif message_type == "share_chat":
        return "[分享的聊天]"
    elif message_type == "image":
        return "[图片]"
    elif message_type == "file":
        return "[文件]"
    return ""


def extract_text_from_post_elements(elements: List[Any]) -> str:
    """Extract text from post message elements."""
    texts = []
    if not elements:
        return ""

    for row in elements:
        if not isinstance(row, list):
            continue
        for elem in row:
            if isinstance(elem, dict):
                tag = elem.get("tag", "")
                if tag == "text":
                    texts.append(elem.get("text", ""))
                elif tag == "at":
                    user_name = elem.get("user_name", "用户")
                    texts.append(f"@{user_name}")
                elif tag == "link":
                    texts.append(elem.get("text", elem.get("title", "")))

    return "".join(texts)


def check_bot_mentioned(text: str, bot_open_id: Optional[str] = None) -> bool:
    """Check if bot was mentioned in message."""
    if not text:
        return False

    for pattern in BOT_MENTION_PATTERNS:
        if pattern.search(text):
            return True

    return False


def strip_bot_mentions(text: str) -> str:
    """Remove bot mentions from text."""
    result = text
    for pattern in BOT_MENTION_PATTERNS:
        result = pattern.sub("", result)
    return result.strip()


def parse_command(text: str) -> Optional[Dict[str, Any]]:
    """
    Parse command from message text.
    Supports: !root, !cmd, /help, etc.
    """
    text = text.strip()

    if text.startswith("!root "):
        return {
            "type": "privileged",
            "command": text[6:].strip(),
        }

    if text.startswith("!cmd "):
        return {
            "type": "sandboxed",
            "command": text[5:].strip(),
        }

    if text.lower() in ("/help", "/start", "/stop"):
        return {
            "type": "system",
            "command": text.lower(),
        }

    return None


def is_high_risk_command(text: str) -> bool:
    """Check if command requires elevated privileges."""
    text_lower = text.lower().strip()

    dangerous_prefixes = [
        "rm -rf",
        "del /s /q",
        "format",
        "shutdown",
        "reboot",
        "systemctl",
        "kill -9",
        "taskkill",
        "net user",
        "reg add",
    ]

    for prefix in dangerous_prefixes:
        if text_lower.startswith(prefix):
            return True

    return False


def build_command_payload(
    command: str,
    requires_root: bool = False,
    message_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build command payload for approval queue."""
    import os

    is_windows = os.name == "nt"

    if is_windows:
        cmd = "cmd.exe"
        args = ["/c", command]
    else:
        cmd = "sh"
        args = ["-lc", command]

    return {
        "cmd": cmd,
        "args": args,
        "requires_root": requires_root,
        "feishu_message_id": message_id,
    }
