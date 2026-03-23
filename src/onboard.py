from __future__ import annotations

"""
Pebble onboard CLI（最小版）：
- 引导配置 Vault（提醒设置 PEBBLE_VAULT_PASSWORD）
- 引导配置 Feishu appId/appSecret/token 等
- 使用 save_user_config 加密写入 configs/user_config.enc.yaml
"""

from getpass import getpass
from typing import Any, Dict, Optional

from src.config.loader import save_user_config


def _ask_yn(prompt: str, default: bool = True) -> bool:
    suffix = " [Y/n]: " if default else " [y/N]: "
    while True:
        ans = input(prompt + suffix).strip().lower()
        if not ans:
            return default
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False
        print("请输入 y 或 n。")


def _ask_str(prompt: str, *, required: bool = True, default: Optional[str] = None, secret: bool = False) -> str:
    while True:
        if secret:
            val = getpass(prompt + (": " if not default else f"（默认：{default}）: "))
        else:
            val = input(prompt + (": " if not default else f"（默认：{default}）: ")).strip()
        if not val and default is not None:
            return default
        if not val and required:
            print("该项不能为空。")
            continue
        return val


def run_onboard() -> None:
    print("=== Pebble Onboard 向导（配置 Vault 与 Feishu） ===")

    # 1) 配置用于加密 user_config 的主密码（与 Vault 密码独立）
    print("\n1) 配置加密配置文件的主密码")
    master_password = _ask_str("请输入一个用于加密配置（user_config）的主密码", secret=True)
    confirm = getpass("请再次输入主密码以确认: ")
    if confirm != master_password:
        print("两次输入不一致，请重新运行 pebble onboard。")
        return

    # 2) 提示 Vault 密码（不写入 config，只提醒设置环境变量）
    print(
        "\n2) Vault（加密记忆库）\n"
        "Vault 已在默认配置中启用，Pebble 使用环境变量 PEBBLE_VAULT_PASSWORD 派生数据库加密密钥。\n"
        "请在 shell 中设置，例如：\n"
        "  Windows PowerShell:  setx PEBBLE_VAULT_PASSWORD \"your-strong-pass\"\n"
    )

    # 3) Feishu 配置
    print("\n3) 配置 Feishu / Lark 机器人（可选）")
    enable_feishu = _ask_yn("是否现在配置 Feishu 机器人？", default=False)

    user_cfg: Dict[str, Any] = {}
    channels_cfg: Dict[str, Any] = {}

    if enable_feishu:
        print("\n请在飞书开放平台创建自建应用，并准备以下信息：")
        feishu_app_id = _ask_str("Feishu App ID (app_id)")
        feishu_app_secret = _ask_str("Feishu App Secret (app_secret)", secret=True)
        feishu_verification_token = _ask_str("Feishu Verification Token", required=False, default="")
        feishu_encrypt_key = _ask_str("Feishu Encrypt Key（如未开启加密可留空）", required=False, default="")

        channels_cfg.update(
            {
                "feishu_enabled": True,
                "feishu_app_id": feishu_app_id,
                "feishu_app_secret": feishu_app_secret,
            }
        )
        if feishu_verification_token:
            channels_cfg["feishu_verification_token"] = feishu_verification_token
        if feishu_encrypt_key:
            channels_cfg["feishu_encrypt_key"] = feishu_encrypt_key

    if channels_cfg:
        user_cfg["channels"] = channels_cfg

    if not user_cfg:
        print("未更改任何配置。")
        return

    print("\n正在保存加密配置到 configs/user_config.enc.yaml ...")
    save_user_config(user_cfg, user_password=master_password, encrypt=True)
    print("已完成。你可以运行：")
    print("  pebble --server --no-cli")

