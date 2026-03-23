"""
Pebble entry point.

Deployable Phase 5:
- `python -m src.main` runs local CLI chat loop.
- `python -m src.main --server` starts FastAPI (Feishu webhook) and local CLI approval loop.
"""

from __future__ import annotations


def main(argv: list[str] | None = None) -> None:
    import argparse
    import threading
    import time

    from src.config.loader import load_config
    from src.skills.registry import load_registry
    from src.brain.planner import Planner
    from src.brain.ollama_client import OllamaClient
    from src.memory.vault import Vault
    from src.channels.cli import CliApp
    from src.channels.feishu import FeishuConfig, create_app
    from src.channels.feishu_api import FeishuApiClient
    from src.onboard import run_onboard

    parser = argparse.ArgumentParser(prog="pebble")
    parser.add_argument("command", nargs="?", help="Optional command: onboard")
    parser.add_argument("--server", action="store_true", help="Start FastAPI server + local CLI approval loop")
    parser.add_argument("--no-cli", action="store_true", help="Server mode only (no local CLI loop)")
    parser.add_argument("--host", default="127.0.0.1", help="Server bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Server bind port (default: 8000)")
    args = parser.parse_args(argv)

    if args.command == "onboard":
        run_onboard()
        return

    cfg = load_config()
    if not cfg:
        print("Pebble: no config.")
        return

    # Load skills (SSG enforced in loader)
    registry = load_registry(cfg.skills.repo_path, require_signature=False)

    # Optional Vault (password from env to avoid prompts in Phase 4)
    vault = None
    vault_pw = _get_env(cfg.env_prefix + "VAULT_PASSWORD")
    if cfg.vault.enabled and vault_pw:
        vault = Vault.from_password(cfg.vault.path, vault_pw)

    # Optional Ollama
    ollama = None
    model = _get_env(cfg.env_prefix + "OLLAMA_MODEL")
    if model:
        ollama = OllamaClient(model=model)

    planner = Planner(registry=registry, vault=vault, ollama=ollama)

    if not args.server:
        print("Pebble ready. Type a message (or 'quit').")
        while True:
            msg = input("> ").strip()
            if msg.lower() in ("quit", "exit"):
                break
            res = planner.handle(msg)
            print(res.output)
        return

    if vault is None:
        print("Server 模式要求启用 Vault（用于待审批队列加密存储）。请设置 PEBBLE_VAULT_PASSWORD。")
        return

    # Start FastAPI (Gateway + Feishu webhook) in background thread, then run CLI approval loop.
    feishu_cfg = FeishuConfig(
        app_id=cfg.channels.feishu_app_id,
        app_secret=cfg.channels.feishu_app_secret,
        verification_token=cfg.channels.feishu_verification_token,
        encrypt_key=cfg.channels.feishu_encrypt_key,
        api_base_url=cfg.channels.feishu_base_url or "https://open.feishu.cn",
        pending_tag=cfg.channels.feishu_pending_tag,
        connection_mode="websocket" if cfg.channels.feishu_enabled else "webhook",
    )

    app = create_app(
        vault=vault,
        cfg=feishu_cfg,
        dashboard_info={
            "version": "0.1.0",
            "vault_enabled": cfg.vault.enabled,
            "vault_path": str(cfg.vault.path),
            "skills_repo_path": str(cfg.skills.repo_path),
        },
    )

    # Start WebSocket runner if enabled
    ws_runner = None
    if cfg.channels.feishu_enabled and feishu_cfg.connection_mode == "websocket" and cfg.channels.feishu_app_id and cfg.channels.feishu_app_secret:
        from src.channels.feishu_ws import FeishuWSRunner, FeishuWSConfig
        from src.channels.feishu import handle_feishu_event

        ws_cfg = FeishuWSConfig(
            app_id=cfg.channels.feishu_app_id,
            app_secret=cfg.channels.feishu_app_secret,
            encrypt_key=cfg.channels.feishu_encrypt_key,
        )

        def ws_event_handler(event: Dict[str, Any]) -> None:
            import asyncio
            from src.channels.feishu import FeishuEventHandler
            from src.channels.feishu_api import FeishuApiClient

            handler = FeishuEventHandler(
                vault=vault,
                cfg=feishu_cfg,
                api=feishu_api,
            )
            asyncio.run(handle_feishu_event(event, handler, feishu_api))

        ws_runner = FeishuWSRunner(cfg=ws_cfg, on_event=ws_event_handler)
        ws_runner.start()
        print(f"Feishu WebSocket mode enabled")

    def _serve() -> None:
        import uvicorn

        uvicorn.run(app, host=args.host, port=args.port, log_level="info")

    t = threading.Thread(target=_serve, daemon=True)
    t.start()
    print(f"Server running on http://{args.host}:{args.port}  (Feishu webhook: /feishu/webhook)")

    feishu_api = None
    if cfg.channels.feishu_app_id and cfg.channels.feishu_app_secret:
        feishu_api = FeishuApiClient(app_id=cfg.channels.feishu_app_id, app_secret=cfg.channels.feishu_app_secret)

    if args.no_cli:
        print("Server-only mode. Press CTRL+C to stop.")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return

    try:
        CliApp(
            planner=planner,
            vault=vault,
            pending_tag=cfg.channels.feishu_pending_tag,
            feishu_api=feishu_api,
        ).run()
    except KeyboardInterrupt:
        return


def _get_env(k: str) -> str:
    import os

    return os.environ.get(k, "").strip()


if __name__ == "__main__":
    main()
