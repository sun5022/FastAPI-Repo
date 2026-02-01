# Notification/core/queue.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import time
from dataclasses import dataclass
from queue import Queue
from typing import Dict, Optional


@dataclass(frozen=True)
class NotifyEvent:
    source: str          # SLACK / GMAIL / CURSOR / TEST 등
    text: str            # 표시 문자열
    dedup_key: str       # 중복 방지 키 (동일 이벤트 판단용)
    created_at: float


class NotifyQueue:
    """
    - 이벤트는 thread-safe Queue로 받고,
    - UI 스레드는 poll로 꺼내서 처리합니다.
    - dedup_window_seconds 내 동일 dedup_key는 무시할 수 있습니다.
    """
    def __init__(self, dedup_window_seconds: int = 10):
        self._queue: Queue[NotifyEvent] = Queue()
        self._last_seen: Dict[str, float] = {}
        self._dedup_window_seconds = dedup_window_seconds

    def put(self, event: NotifyEvent) -> None:
        now = time.time()
        last = self._last_seen.get(event.dedup_key)
        if last is not None and (now - last) < self._dedup_window_seconds:
            return
        self._last_seen[event.dedup_key] = now
        self._queue.put(event)

    def get_nowait(self) -> Optional[NotifyEvent]:
        try:
            return self._queue.get_nowait()
        except Exception:
            return None

    def empty(self) -> bool:
        return self._queue.empty()
