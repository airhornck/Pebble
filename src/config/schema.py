# Pebble config schema - Pydantic models for strict validation.
# Prevents config injection and ensures type safety.

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, field_validator

PEBBLE_HOME = Path(os.environ.get("PEBBLE_HOME", Path.home() / "Pebble"))


class VaultConfig(BaseModel):
    """Memory vault (SQLCipher) settings."""

    path: Path = Field(default=PEBBLE_HOME / "configs" / "vault.db", description="DB path")
    enabled: bool = True


class SkillConfig(BaseModel):
    """Skill registry and security settings."""

    repo_path: Path = Field(default=PEBBLE_HOME / "skills_repo", description="Skills directory")
    require_signature: bool = True
    allow_unsigned: bool = False


class ChannelConfig(BaseModel):
    """Channel (CLI/Feishu) base settings - aligned with OpenClaw."""

    cli_enabled: bool = True
    feishu_enabled: bool = False
    feishu_app_id: Optional[str] = None
    feishu_app_secret: Optional[str] = None
    feishu_verification_token: Optional[str] = None
    feishu_encrypt_key: Optional[str] = None
    feishu_base_url: Optional[str] = None
    feishu_pending_tag: str = "pending.feishu"
    feishu_connection_mode: str = "websocket"


class ModelProviderConfig(BaseModel):
    """Individual model provider configuration."""

    provider: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model_name: str
    enabled: bool = True
    temperature: float = 0.7
    max_tokens: int = 4096


class ModelConfig(BaseModel):
    """AI model configuration (OpenClaw-style)."""

    default_model: str = "ollama"
    models: Dict[str, ModelProviderConfig] = Field(default_factory=dict)
    main_model: str = "ollama"
    micro_model: str = "phi3"


class ExecutionConfig(BaseModel):
    """Execution behavior settings."""

    timeout: int = Field(default=300, ge=1, le=3600)
    sandbox_enabled: bool = True
    allow_privilege_escalation: bool = True


class MemoryConfig(BaseModel):
    """Memory and storage settings."""

    vault_enabled: bool = True
    max_history: int = Field(default=100, ge=0)


class SecurityConfig(BaseModel):
    """Security settings."""

    require_signature: bool = True
    allow_unsigned: bool = False
    ssg_enabled: bool = True
    audit_enabled: bool = True


class AgentConfig(BaseModel):
    """Agent behavior configuration (OpenClaw-style)."""

    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)


class PebbleConfig(BaseModel):
    """
    Root config model. All user-provided config is validated against this.
    Sensitive fields (keys matching _key, _secret, etc.) are encrypted on write.
    """

    model_config = {"extra": "forbid"}

    vault: VaultConfig = Field(default_factory=VaultConfig)
    skills: SkillConfig = Field(default_factory=SkillConfig)
    channels: ChannelConfig = Field(default_factory=ChannelConfig)

    model: ModelConfig = Field(default_factory=ModelConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)

    env_prefix: str = Field(default="PEBBLE_", description="Env var prefix")
    debug: bool = False

    @field_validator("env_prefix", mode="before")
    @classmethod
    def coerce_env_prefix(cls, v: Any) -> str:
        return str(v).strip() if v else "PEBBLE_"


# Keys that are considered sensitive and must be encrypted at rest.
# Used by loader to detect and encrypt before writing to disk.
SENSITIVE_KEY_PATTERNS = (
    "_key",
    "_secret",
    "_token",
    "password",
    "api_key",
    "app_secret",
)
