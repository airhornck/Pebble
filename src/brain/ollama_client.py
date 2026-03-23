from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests


@dataclass
class ChatMessage:
    role: str
    content: str


class OllamaClient:
    """
    Minimal Ollama HTTP client.
    Requires Ollama running locally (default http://127.0.0.1:11434).
    """

    def __init__(self, base_url: str = "http://127.0.0.1:11434", model: str = "llama3") -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    def chat(self, messages: List[ChatMessage], *, temperature: float = 0.2, timeout: int = 60) -> str:
        url = f"{self.base_url}/api/chat"
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {"temperature": temperature},
        }
        r = requests.post(url, json=payload, timeout=timeout)
        r.raise_for_status()
        obj = r.json()
        # Ollama returns {"message": {"role": "...", "content": "..."}, ...}
        return str(obj.get("message", {}).get("content", ""))

