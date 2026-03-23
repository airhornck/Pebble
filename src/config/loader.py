# Pebble config loader: hierarchical YAML/JSON, env substitution, encrypt sensitive keys.
# Reuses OpenClaw-style layering (default + user override); adds encryption and Pydantic validation.

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from pydantic import ValidationError

from src.config.schema import PEBBLE_HOME, PebbleConfig, SENSITIVE_KEY_PATTERNS
from src.config.secrets_manager import SecretsManager, DEFAULT_SALT_PATH

DEFAULT_CONFIG_DIR = PEBBLE_HOME / "configs"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "default.yaml"
MODEL_CONFIG_PATH = DEFAULT_CONFIG_DIR / "model_config.yaml"
AGENT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "agent_config.yaml"
USER_CONFIG_PLAIN = DEFAULT_CONFIG_DIR / "user_config.yaml"
USER_CONFIG_ENC = DEFAULT_CONFIG_DIR / "user_config.enc"
USER_CONFIG_ENC_YAML = DEFAULT_CONFIG_DIR / "user_config.enc.yaml"


def _env_substitute(value: str, prefix: str = "PEBBLE_") -> str:
    """Replace ${VAR} or ${VAR:-default} with os.environ.get(VAR, default)."""
    def repl(m: re.Match) -> str:
        var = m.group(1)
        default = m.group(2)
        key = var if prefix in var else f"{prefix}{var}"
        return os.environ.get(key, default or "")
    return re.sub(r"\$\{([^}:]+)(?::-([^}]*))?\}", repl, value)


def _deep_env_substitute(obj: Any, prefix: str) -> Any:
    """Recursively substitute env vars in string values."""
    if isinstance(obj, dict):
        return {k: _deep_env_substitute(v, prefix) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deep_env_substitute(i, prefix) for i in obj]
    if isinstance(obj, str):
        return _env_substitute(obj, prefix)
    return obj


def _load_yaml(path: Path) -> Dict[str, Any]:
    """Load a YAML file; return {} if missing or invalid."""
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if isinstance(data, dict) else {}


def _merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge override into base (override wins)."""
    out = dict(base)
    for k, v in override.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(
    *,
    config_dir: Optional[Path] = None,
    user_password: Optional[str] = None,
    env_prefix: str = "PEBBLE_",
) -> Optional[PebbleConfig]:
    """
    Load config with hierarchical layering (OpenClaw-style):
    - default.yaml <- model_config.yaml <- agent_config.yaml <- user_config (plain or encrypted)
    - Sensitive keys in merged raw dict are decrypted in-memory
    - Enforce Pydantic schema; return None on validation error
    """
    config_dir = config_dir or DEFAULT_CONFIG_DIR
    default_path = config_dir / "default.yaml"
    base = _load_yaml(default_path)
    if not base:
        base = {}

    model_config_data = _load_yaml(config_dir / "model_config.yaml")
    if model_config_data:
        base["model"] = model_config_data

    agent_config_data = _load_yaml(config_dir / "agent_config.yaml")
    if agent_config_data:
        base["agent"] = agent_config_data

    user_raw: Dict[str, Any] = {}
    enc_path = config_dir / "user_config.enc.yaml"
    plain_path = config_dir / "user_config.yaml"

    if user_password and enc_path.exists():
        raw_enc = _load_yaml(enc_path)
        if raw_enc:
            salt_path = config_dir / ".salt"
            sm = SecretsManager.from_password(user_password, salt_path)
            user_raw = sm.decrypt_config(raw_enc)
    if not user_raw and plain_path.exists():
        user_raw = _load_yaml(plain_path)

    merged = _merge(base, user_raw)
    merged = _deep_env_substitute(merged, env_prefix)
    allowed = {"vault", "skills", "channels", "model", "agent", "env_prefix", "debug"}
    merged = {k: v for k, v in merged.items() if k in allowed}

    try:
        return PebbleConfig.model_validate(merged)
    except ValidationError:
        return None


def save_user_config(
    data: Dict[str, Any],
    *,
    config_dir: Optional[Path] = None,
    user_password: str,
    encrypt: bool = True,
) -> bool:
    """
    Save user config. If encrypt=True, detect sensitive keys, encrypt their values,
    and write to user_config.enc.yaml and .salt; otherwise write plain user_config.yaml.
    """
    config_dir = config_dir or DEFAULT_CONFIG_DIR
    config_dir.mkdir(parents=True, exist_ok=True)
    salt_path = config_dir / ".salt"

    if encrypt:
        sm = SecretsManager.from_password(user_password, salt_path)
        to_write = sm.encrypt_config(data)
        out_path = config_dir / "user_config.enc.yaml"
        with open(out_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(to_write, f, default_flow_style=False, allow_unicode=True)
    else:
        out_path = config_dir / "user_config.yaml"
        with open(out_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, default_flow_style=False, allow_unicode=True)
    return True
