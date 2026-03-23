from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable, Dict, Any, Optional

from larksuiteoapi import Config, DOMAIN_FEISHU, AppSettings, Logger, LEVEL_INFO
from larksuiteoapi.ws import WebSocketClient, EventDispatcher


@dataclass
class FeishuWSConfig:
    app_id: str
    app_secret: str
    encrypt_key: Optional[str] = None
    verification_token: Optional[str] = None


class FeishuWSRunner:
    """
    最小版 Feishu WebSocket 事件监听器。

    用法：
        runner = FeishuWSRunner(cfg, on_event=your_handler)
        runner.start()
    """

    def __init__(
        self,
        cfg: FeishuWSConfig,
        on_event: Callable[[Dict[str, Any]], None],
    ) -> None:
        self._cfg = cfg
        self._on_event = on_event
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = False

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_flag = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_flag = True

    def _run(self) -> None:
        # Lark/OpenFeishu Python SDK 配置
        app_settings = AppSettings(
            app_id=self._cfg.app_id,
            app_secret=self._cfg.app_secret,
            verification_token=self._cfg.verification_token or "",
            encrypt_key=self._cfg.encrypt_key or "",
        )
        conf = Config.new_internal_app_settings_config(
            DOMAIN_FEISHU,
            app_settings,
            Logger(level=LEVEL_INFO, logger=None),
        )

        dispatcher = EventDispatcher(conf)

        @dispatcher.register("im.message.receive_v1")
        def _handle_im_message(event: Dict[str, Any]) -> None:  # type: ignore[no-redef]
            try:
                self._on_event(event)
            except Exception:
                # 这里不要 raise，避免打断 SDK 内部循环
                pass

        ws_client = WebSocketClient(conf, dispatcher)
        while not self._stop_flag:
            try:
                ws_client.start()  # 阻塞，内部处理重连
            except Exception:
                # 简单退避重试；实际可加 backoff/log
                import time

                time.sleep(5)