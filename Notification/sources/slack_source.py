# Notification/sources/slack_source.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import threading
import time
from typing import Callable, List, Optional

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler


class SlackSource:
    """
    Socket Mode 기반 최소 구현:
    - DM / 멘션 메시지를 수신하여 콜백으로 전달
    - 채널 제한(allowed_channel_ids)이 있으면 해당 채널만 허용
    """
    def __init__(
        self,
        app_token: str,
        bot_token: str,
        allowed_channel_ids: List[str],
        on_message: Callable[[str, str, str], None],  # source, text, dedup_key
        on_status_change: Optional[Callable[[str, Optional[str]], None]] = None,  # status, error
    ):
        self.app_token = app_token
        self.bot_token = bot_token
        self.allowed_channel_ids = [c.strip() for c in allowed_channel_ids if c.strip()]
        self.on_message = on_message
        self.on_status_change = on_status_change

        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()

    def start(self) -> None:
        if not self.app_token or not self.bot_token:
            return
        self._thread = threading.Thread(target=self._run, name="SlackSource", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_flag.set()

    def _run(self) -> None:
        app = App(token=self.bot_token)

        @app.event("message")
        def handle_message_events(body, event, say, logger):
            if self._stop_flag.is_set():
                return

            channel = event.get("channel", "")
            if self.allowed_channel_ids and channel not in self.allowed_channel_ids:
                return

            subtype = event.get("subtype")
            if subtype is not None:
                return

            user = event.get("user", "")
            text = (event.get("text") or "").strip()
            if not text:
                return

            is_dm = channel.startswith("D")
            is_mention = "<@" in text

            if not is_dm and not is_mention:
                return

            short_text = text
            if len(short_text) > 220:
                short_text = short_text[:220] + "…"

            msg = f"[SLACK] {user} : {short_text}"
            dedup_key = f"slack:{channel}:{event.get('ts', '')}:{user}"

            self.on_message("SLACK", msg, dedup_key)

        handler = SocketModeHandler(app, self.app_token)

        # Slack Bolt는 내부 loop를 잡으므로 stop 처리 시 강제 종료가 필요할 수 있음.
        # 여기서는 프로세스 종료 시 daemon thread로 함께 내려가게 두고,
        # stop_flag만 논리적으로 관리합니다.
        try:
            if self.on_status_change:
                self.on_status_change("CONNECTING", None)
            handler.start()
            if self.on_status_change:
                self.on_status_change("CONNECTED", None)
        except Exception as e:
            # 연결 실패 시 잠시 대기 후 종료
            if self.on_status_change:
                self.on_status_change("ERROR", str(e))
            time.sleep(2)
            return
