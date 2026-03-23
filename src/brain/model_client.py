"""
Unified Model Client - 支持多种 AI 模型提供商

支持的提供商:
- Ollama (本地)
- OpenAI
- Anthropic (Claude)
- Google (Gemini)
- DeepSeek
- Moonshot (Kimi)

双模型模式:
- Main Model: 处理复杂任务
- Micro Model: 轻量提取/路由
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests


@dataclass
class ChatMessage:
    """聊天消息"""
    role: str  # system, user, assistant
    content: str


@dataclass
class ChatCompletion:
    """聊天完成响应"""
    content: str
    model: str
    usage: Dict[str, int]


class BaseModelClient(ABC):
    """模型客户端基类"""

    def __init__(self, api_key: str = "", base_url: str = "", model: str = ""):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model

    @abstractmethod
    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatCompletion:
        """发送聊天请求"""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """检查是否可用"""
        pass


class OllamaClient(BaseModelClient):
    """Ollama 本地模型客户端"""

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3"):
        super().__init__(base_url=base_url, model=model)

    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatCompletion:
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", 0.7),
                "num_predict": kwargs.get("max_tokens", 4096),
            }
        }
        
        response = requests.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        
        result = response.json()
        return ChatCompletion(
            content=result.get("message", {}).get("content", ""),
            model=self.model,
            usage={"prompt_tokens": 0, "completion_tokens": 0}
        )

    def is_available(self) -> bool:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            return response.status_code == 200
        except Exception:
            return False

    def list_models(self) -> List[str]:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                return [m["name"] for m in response.json().get("models", [])]
        except Exception:
            pass
        return []


class OpenAIClient(BaseModelClient):
    """OpenAI 客户端"""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o"
    ):
        super().__init__(api_key=api_key, base_url=base_url, model=model)

    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatCompletion:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": kwargs.get("temperature", 0.7),
            "max_tokens": kwargs.get("max_tokens", 4096),
        }
        
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        
        result = response.json()
        return ChatCompletion(
            content=result["choices"][0]["message"]["content"],
            model=result.get("model", self.model),
            usage=result.get("usage", {})
        )

    def is_available(self) -> bool:
        if not self.api_key:
            return False
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            response = requests.get(
                f"{self.base_url}/models",
                headers=headers,
                timeout=5
            )
            return response.status_code == 200
        except Exception:
            return False


class DeepSeekClient(OpenAIClient):
    """DeepSeek 客户端 (兼容 OpenAI API)"""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.deepseek.com/v1",
        model: str = "deepseek-chat"
    ):
        super().__init__(api_key=api_key, base_url=base_url, model=model)


class KimiClient(OpenAIClient):
    """Kimi (Moonshot AI) 客户端"""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.moonshot.cn/v1",
        model: str = "kimi-k2.5"
    ):
        super().__init__(api_key=api_key, base_url=base_url, model=model)


class AnthropicClient(BaseModelClient):
    """Anthropic Claude 客户端"""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.anthropic.com",
        model: str = "claude-3-5-sonnet-20241022"
    ):
        super().__init__(api_key=api_key, base_url=base_url, model=model)

    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatCompletion:
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json"
        }
        
        system_msg = ""
        filtered_messages = []
        for m in messages:
            if m.role == "system":
                system_msg = m.content
            else:
                filtered_messages.append(m)
        
        payload = {
            "model": self.model,
            "max_tokens": kwargs.get("max_tokens", 4096),
            "temperature": kwargs.get("temperature", 0.7),
            "system": system_msg,
            "messages": [{"role": m.role, "content": m.content} for m in filtered_messages]
        }
        
        response = requests.post(
            f"{self.base_url}/v1/messages",
            headers=headers,
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        
        result = response.json()
        return ChatCompletion(
            content=result["content"][0]["text"],
            model=result.get("model", self.model),
            usage=result.get("usage", {})
        )

    def is_available(self) -> bool:
        if not self.api_key:
            return False
        return True


class GoogleClient(BaseModelClient):
    """Google Gemini 客户端"""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://generativelanguage.googleapis.com/v1",
        model: str = "gemini-2.0-flash-exp"
    ):
        super().__init__(api_key=api_key, base_url=base_url, model=model)

    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatCompletion:
        contents = []
        for m in messages:
            if m.role != "system":
                contents.append({"role": m.role, "parts": [{"text": m.content}]})
        
        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": kwargs.get("temperature", 0.7),
                "maxOutputTokens": kwargs.get("max_tokens", 4096),
            }
        }
        
        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        
        result = response.json()
        content = result["candidates"][0]["content"]["parts"][0]["text"]
        
        return ChatCompletion(
            content=content,
            model=self.model,
            usage={}
        )

    def is_available(self) -> bool:
        if not self.api_key:
            return False
        try:
            url = f"{self.base_url}/models?key={self.api_key}"
            response = requests.get(url, timeout=5)
            return response.status_code == 200
        except Exception:
            return False


class ModelFactory:
    """模型工厂 - 创建对应的客户端"""

    PROVIDERS = {
        "ollama": OllamaClient,
        "openai": OpenAIClient,
        "deepseek": DeepSeekClient,
        "kimi": KimiClient,
        "moonshot": KimiClient,
        "anthropic": AnthropicClient,
        "claude": AnthropicClient,
        "google": GoogleClient,
        "gemini": GoogleClient,
    }

    @classmethod
    def create(cls, provider: str, config: Dict[str, Any]) -> Optional[BaseModelClient]:
        """创建模型客户端"""
        provider = provider.lower()
        
        if provider not in cls.PROVIDERS:
            return None
        
        client_cls = cls.PROVIDERS[provider]
        
        if provider == "ollama":
            return client_cls(
                base_url=config.get("base_url", "http://localhost:11434"),
                model=config.get("model_name", "llama3")
            )
        else:
            return client_cls(
                api_key=config.get("api_key", ""),
                base_url=config.get("base_url", ""),
                model=config.get("model_name", "")
            )


class DualModelManager:
    """
    双模型管理器
    
    - Main Model: 处理复杂任务 (规划、生成)
    - Micro Model: 轻量任务 (提取、路由、意图分类)
    """

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.main_client: Optional[BaseModelClient] = None
        self.micro_client: Optional[BaseModelClient] = None
        
        self._init_clients()

    def _init_clients(self):
        """初始化客户端"""
        models_config = self.config.get("models", {})
        
        main_model_name = self.config.get("main_model", "ollama")
        micro_model_name = self.config.get("micro_model", "phi3")
        
        main_cfg = models_config.get(main_model_name, {})
        if main_cfg:
            self.main_client = ModelFactory.create(main_model_name, main_cfg)
        
        micro_cfg = models_config.get(micro_model_name, {})
        if micro_cfg:
            self.micro_client = ModelFactory.create(micro_model_name, micro_cfg)
        
        if not self.main_client:
            self.main_client = OllamaClient()
        if not self.micro_client:
            self.micro_client = OllamaClient(base_url="http://localhost:11434", model="phi3")

    def chat_main(self, messages: List[ChatMessage], **kwargs) -> ChatCompletion:
        """使用主模型聊天"""
        if not self.main_client or not self.main_client.is_available():
            return ChatCompletion(
                content="主模型不可用",
                model="unavailable",
                usage={}
            )
        return self.main_client.chat(messages, **kwargs)

    def chat_micro(self, messages: List[ChatMessage], **kwargs) -> ChatCompletion:
        """使用微模型聊天"""
        if not self.micro_client or not self.micro_client.is_available():
            return ChatCompletion(
                content="微模型不可用",
                model="unavailable",
                usage={}
            )
        return self.micro_client.chat(messages, **kwargs)

    def is_main_available(self) -> bool:
        return self.main_client is not None and self.main_client.is_available()

    def is_micro_available(self) -> bool:
        return self.micro_client is not None and self.micro_client.is_available()

    def get_status(self) -> Dict[str, Any]:
        """获取模型状态"""
        return {
            "main_model": self.config.get("main_model", "ollama"),
            "micro_model": self.config.get("micro_model", "phi3"),
            "main_available": self.is_main_available(),
            "micro_available": self.is_micro_available(),
            "providers": list(self.config.get("models", {}).keys()),
        }
