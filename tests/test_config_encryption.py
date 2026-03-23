# Phase 1: Verify config with API key is saved encrypted and loaded correctly.
# Security: sensitive keys must never appear in plaintext on disk.

from pathlib import Path
import tempfile
import os

import pytest


@pytest.fixture
def config_dir(tmp_path):
    """Isolated config directory for each test."""
    (tmp_path / "default.yaml").write_text("vault:\n  enabled: true\nskills:\n  repo_path: skills_repo\n")
    return tmp_path


def test_sensitive_value_encrypted_on_disk(config_dir):
    """Config containing an API key must be stored encrypted (no plaintext secret in file)."""
    from src.config.loader import save_user_config
    from src.config.secrets_manager import SecretsManager, DEFAULT_SALT_PATH

    password = "test-master-secret"
    user_data = {
        "channels": {
            "feishu_enabled": True,
            "feishu_app_secret": "sk-secret-api-key-12345",
        }
    }
    save_user_config(user_data, config_dir=config_dir, user_password=password, encrypt=True)

    enc_path = config_dir / "user_config.enc.yaml"
    assert enc_path.exists()
    content = enc_path.read_text(encoding="utf-8")
    # The raw secret must NOT appear in the file (encrypted at rest).
    assert "sk-secret-api-key-12345" not in content
    # Encrypted blobs are stored with _enc marker.
    assert "_enc" in content
    assert "v:" in content  # base64 ciphertext value key


def test_encrypted_config_loads_correctly(config_dir):
    """Saved encrypted config must load back with correct decrypted values."""
    from src.config.loader import load_config, save_user_config

    password = "test-master-secret"
    secret_value = "my-api-key-xyz"
    save_user_config(
        {"channels": {"feishu_app_secret": secret_value}},
        config_dir=config_dir,
        user_password=password,
        encrypt=True,
    )

    cfg = load_config(config_dir=config_dir, user_password=password)
    assert cfg is not None
    assert cfg.channels.feishu_app_secret == secret_value


def test_load_without_password_does_not_expose_secrets(config_dir):
    """If only encrypted user config exists and no password given, user overrides are not applied."""
    from src.config.loader import load_config, save_user_config

    save_user_config(
        {"channels": {"feishu_app_secret": "hidden"}},
        config_dir=config_dir,
        user_password="pass",
        encrypt=True,
    )
    # Load without password: should get default config only (no user_config.enc.yaml decrypted).
    cfg = load_config(config_dir=config_dir, user_password=None)
    assert cfg is not None
    # Default has feishu_app_secret None; we must not see "hidden".
    assert cfg.channels.feishu_app_secret is None


def test_crypto_roundtrip():
    """Crypto: encrypt then decrypt returns original."""
    from src.utils.crypto import derive_key_from_password, encrypt_str, decrypt_str

    key, salt = derive_key_from_password("password123")
    plain = "sensitive-data"
    cipher = encrypt_str(plain, key)
    assert cipher != plain.encode("utf-8")
    assert decrypt_str(cipher, key) == plain


def test_crypto_wrong_key_fails():
    """Decrypting with wrong key must fail (not return garbage)."""
    from src.utils.crypto import derive_key_from_password, encrypt_str, decrypt_ciphertext

    key1, _ = derive_key_from_password("pass1")
    key2, _ = derive_key_from_password("pass2")
    cipher = encrypt_str("secret", key1)
    with pytest.raises(Exception):  # cryptography.exceptions.InvalidTag or similar
        decrypt_ciphertext(cipher, key2)
