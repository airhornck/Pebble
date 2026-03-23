from __future__ import annotations

"""
Feishu OpenAPI client - Complete implementation aligned with OpenClaw.

Features:
- Token management (tenant_access_token, user_access_token)
- Message sending (text, post, image, file, card)
- Interactive cards with buttons
- Message retrieval and update
- Image/file upload and download
- Chat management
- User info retrieval
- Typing indicator
"""

import json
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests


@dataclass
class FeishuTokens:
    tenant_access_token: str
    expires_at: float


class FeishuApiClient:
    def __init__(
        self,
        *,
        app_id: str,
        app_secret: str,
        base_url: str = "https://open.feishu.cn",
        timeout: int = 30,
    ) -> None:
        self.app_id = app_id
        self.app_secret = app_secret
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._tokens: Optional[FeishuTokens] = None

    def _get_tenant_token(self) -> str:
        now = time.time()
        if self._tokens and self._tokens.expires_at - now > 30:
            return self._tokens.tenant_access_token

        url = f"{self.base_url}/open-apis/auth/v3/tenant_access_token/internal/"
        r = requests.post(
            url,
            json={"app_id": self.app_id, "app_secret": self.app_secret},
            timeout=self.timeout,
        )
        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu token error: {obj.get('msg') or obj}")
        token = str(obj.get("tenant_access_token"))
        expire = int(obj.get("expire", 3600))
        self._tokens = FeishuTokens(tenant_access_token=token, expires_at=now + expire)
        return token

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        token = self._get_tenant_token()
        url = f"{self.base_url}{path}"
        headers = {"Authorization": f"Bearer {token}"}
        
        if method.upper() == "GET":
            r = requests.get(url, headers=headers, params=params, timeout=self.timeout)
        elif method.upper() == "POST":
            r = requests.post(url, headers=headers, json=json_data, timeout=self.timeout)
        elif method.upper() == "PUT":
            r = requests.put(url, headers=headers, json=json_data, timeout=self.timeout)
        elif method.upper() == "DELETE":
            r = requests.delete(url, headers=headers, timeout=self.timeout)
        else:
            raise ValueError(f"Unsupported method: {method}")

        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu API error: {obj.get('msg') or obj}")
        return obj.get("data", {})

    def get_message(self, message_id: str) -> Dict[str, Any]:
        """Fetch message by ID."""
        return self._request("GET", f"/open-apis/im/v1/messages/{message_id}")

    def send_message(
        self,
        receive_id: str,
        msg_type: str = "text",
        content: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Send message to user or chat."""
        payload = {
            "receive_id": receive_id,
            "msg_type": msg_type,
        }
        if content:
            payload["content"] = json.dumps(content, ensure_ascii=False)
        return self._request("POST", "/open-apis/im/v1/messages", json_data=payload)

    def send_text(self, receive_id: str, text: str) -> Dict[str, Any]:
        """Send text message."""
        return self.send_message(receive_id, "text", {"text": text})

    def send_post(
        self,
        receive_id: str,
        title: str,
        content: List[List[Dict[str, Any]]],
    ) -> Dict[str, Any]:
        """Send rich text (post) message."""
        post_content = {
            "zh_cn": {
                "title": title,
                "content": content,
            }
        }
        return self.send_message(receive_id, "post", post_content)

    def reply_message(
        self,
        message_id: str,
        msg_type: str = "text",
        content: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Reply to a message."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/messages/{message_id}/reply"
        payload = {
            "msg_type": msg_type,
        }
        if content:
            payload["content"] = json.dumps(content, ensure_ascii=False)
        
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=self.timeout)
        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu reply error: {obj.get('msg') or obj}")
        return obj.get("data", {})

    def reply_text(self, message_id: str, text: str) -> Dict[str, Any]:
        """Reply with text."""
        return self.reply_message(message_id, "text", {"text": text})

    def reply_post_markdown(
        self,
        message_id: str,
        markdown_text: str,
        reply_in_thread: bool = False,
    ) -> None:
        """Reply to a message using post with markdown."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/messages/{message_id}/reply"
        content = json.dumps(
            {
                "zh_cn": {
                    "content": [
                        [
                            {"tag": "md", "text": markdown_text},
                        ]
                    ]
                }
            },
            ensure_ascii=False,
        )
        payload: Dict[str, Any] = {"msg_type": "post", "content": content}
        if reply_in_thread:
            payload["reply_in_thread"] = True
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=self.timeout)
        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu reply error: {obj.get('msg') or obj}")

    @staticmethod
    def build_markdown_card(text: str) -> Dict[str, Any]:
        """Build simple markdown card - mirrors OpenClaw buildMarkdownCard."""
        return {
            "schema": "2.0",
            "config": {"wide_screen_mode": True},
            "body": {"elements": [{"tag": "markdown", "content": text}]},
        }

    def build_action_card(
        self,
        title: str,
        markdown_content: str,
        header_template: str = "blue",
        buttons: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Build interactive action card with buttons - OpenClaw style."""
        card = {
            "schema": "2.0",
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": title},
                "template": header_template,
            },
            "body": {
                "elements": [
                    {"tag": "markdown", "content": markdown_content},
                ]
            },
        }

        if buttons:
            button_elements = []
            for btn in buttons:
                button_elements.append(btn)
            card["body"]["elements"].append({
                "tag": "div",
                "elements": button_elements
            })

        return card

    def build_button(
        self,
        text: str,
        value: Dict[str, Any],
        button_type: str = "default",
        url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build a button element for action card."""
        btn = {
            "tag": "button",
            "text": {"tag": "lark_md", "content": text},
            "type": button_type,
            "value": value,
        }
        if url:
            btn["url"] = url
        return btn

    def build_approval_card(
        self,
        approval_id: str,
        command: str,
        user: str,
    ) -> Dict[str, Any]:
        """Build approval request card with Approve/Reject buttons."""
        content = f"""**新的执行请求**

**用户**: {user}
**命令**: `{command}`

请确认是否执行此命令。"""

        buttons = [
            self.build_button(
                text="✅ 批准",
                value={"action": "approve", "approval_id": approval_id},
                button_type="primary",
            ),
            self.build_button(
                text="❌ 拒绝",
                value={"action": "reject", "approval_id": approval_id},
                button_type="default",
            ),
        ]

        return self.build_action_card(
            title="执行审批请求",
            markdown_content=content,
            header_template="red",
            buttons=buttons,
        )

    def send_card(
        self,
        receive_id: str,
        card: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Send interactive card message."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/messages"
        payload = {
            "receive_id": receive_id,
            "msg_type": "interactive",
            "content": json.dumps(card, ensure_ascii=False),
        }
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=self.timeout)
        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu send card error: {obj.get('msg') or obj}")
        return obj.get("data", {})

    def reply_card(
        self,
        message_id: str,
        card: Dict[str, Any],
        reply_in_thread: bool = False,
    ) -> None:
        """Reply with interactive card."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/messages/{message_id}/reply"
        payload: Dict[str, Any] = {
            "msg_type": "interactive",
            "content": json.dumps(card, ensure_ascii=False)
        }
        if reply_in_thread:
            payload["reply_in_thread"] = True
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=self.timeout)
        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu card reply error: {obj.get('msg') or obj}")

    def update_message(self, message_id: str, content: Dict[str, Any]) -> Dict[str, Any]:
        """Update message content."""
        return self._request(
            "PUT",
            f"/open-apis/im/v1/messages/{message_id}",
            json_data={"content": json.dumps(content, ensure_ascii=False)}
        )

    def delete_message(self, message_id: str) -> None:
        """Delete a message."""
        self._request("DELETE", f"/open-apis/im/v1/messages/{message_id}")

    def upload_image(self, image_path: str, image_type: str = "message") -> str:
        """Upload image and return image_key."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/images"
        with open(image_path, "rb") as f:
            files = {"image": f}
            data = {"image_type": image_type}
            r = requests.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                files=files,
                data=data,
                timeout=self.timeout,
            )
        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu upload image error: {obj.get('msg') or obj}")
        return obj.get("data", {}).get("image_key", "")

    def send_image(self, receive_id: str, image_key: str) -> Dict[str, Any]:
        """Send image message using image_key."""
        return self.send_message(receive_id, "image", {"image_key": image_key})

    def reply_image(self, message_id: str, image_key: str) -> Dict[str, Any]:
        """Reply with image."""
        return self.reply_message(message_id, "image", {"image_key": image_key})

    def upload_file(self, file_path: str, file_type: str = "stream", file_name: Optional[str] = None) -> str:
        """Upload file and return file_key."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/files"
        
        file_name = file_name or os.path.basename(file_path)
        
        with open(file_path, "rb") as f:
            files = {"file": (file_name, f)}
            data = {"file_type": file_type, "file_name": file_name}
            r = requests.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                files=files,
                data=data,
                timeout=self.timeout,
            )
        r.raise_for_status()
        obj = r.json()
        if int(obj.get("code", -1)) != 0:
            raise RuntimeError(f"feishu upload file error: {obj.get('msg') or obj}")
        return obj.get("data", {}).get("file_key", "")

    def send_file(self, receive_id: str, file_key: str) -> Dict[str, Any]:
        """Send file message using file_key."""
        return self.send_message(receive_id, "file", {"file_key": file_key})

    def download_message_image(self, message_id: str, image_key: str) -> bytes:
        """Download image from message."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/messages/{message_id}/images/{image_key}"
        r = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=self.timeout)
        r.raise_for_status()
        return r.content

    def create_chat(
        self,
        name: str,
        user_id_list: Optional[List[str]] = None,
        chat_id_list: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a new chat (group)."""
        payload: Dict[str, Any] = {"name": name, "user_id_list": user_id_list or []}
        if chat_id_list:
            payload["chat_id_list"] = chat_id_list
        return self._request("POST", "/open-apis/im/v1/chats", json_data=payload)

    def get_chat_info(self, chat_id: str) -> Dict[str, Any]:
        """Get chat information."""
        return self._request("GET", f"/open-apis/im/v1/chats/{chat_id}")

    def add_bot_to_chat(self, chat_id: str) -> Dict[str, Any]:
        """Add bot to chat."""
        return self._request("POST", f"/open-apis/im/v1/chats/{chat_id}/announcements", json_data={})

    def get_user_info(self, user_id: str) -> Dict[str, Any]:
        """Get user information."""
        return self._request("GET", f"/open-apis/contact/v3/users/{user_id}")

    def get_user_list(self, department_id: Optional[str] = None, page_size: int = 100) -> List[Dict[str, Any]]:
        """Get user list."""
        params: Dict[str, Any] = {"page_size": page_size}
        if department_id:
            params["department_id"] = department_id
        data = self._request("GET", "/open-apis/contact/v3/users", params=params)
        return data.get("items", [])

    def send_typing(self, receive_id: str) -> None:
        """Send typing indicator."""
        token = self._get_tenant_token()
        url = f"{self.base_url}/open-apis/im/v1/messages/{receive_id}/typing"
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, timeout=self.timeout)
        if r.status_code != 204:
            r.raise_for_status()

    def send_approval_request(
        self,
        receive_id: str,
        approval_id: str,
        command: str,
        user: str,
    ) -> Dict[str, Any]:
        """Send approval request card with buttons."""
        card = self.build_approval_card(approval_id, command, user)
        return self.send_card(receive_id, card)


import os
from pathlib import Path
