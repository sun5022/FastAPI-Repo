# Notification/core/health.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ConnectionState(Enum):
    """연결 상태"""
    DISABLED = "DISABLED"  # 비활성화됨
    CONNECTING = "CONNECTING"  # 연결 중
    CONNECTED = "CONNECTED"  # 연결됨
    ERROR = "ERROR"  # 오류


@dataclass
class SourceHealth:
    """소스별 Health 정보"""
    enabled: bool = False
    connection_state: ConnectionState = ConnectionState.DISABLED
    last_ok_at: Optional[float] = None
    last_error: Optional[str] = None
    last_event_at: Optional[float] = None

    def update_ok(self) -> None:
        """성공 상태 업데이트"""
        self.connection_state = ConnectionState.CONNECTED
        self.last_ok_at = time.time()
        self.last_error = None

    def update_error(self, error_msg: str) -> None:
        """오류 상태 업데이트"""
        self.connection_state = ConnectionState.ERROR
        self.last_error = error_msg
        self.last_ok_at = None

    def update_connecting(self) -> None:
        """연결 중 상태 업데이트"""
        self.connection_state = ConnectionState.CONNECTING

    def update_event(self) -> None:
        """이벤트 수신 업데이트"""
        self.last_event_at = time.time()

    def set_enabled(self, enabled: bool) -> None:
        """활성화 상태 변경"""
        self.enabled = enabled
        if not enabled:
            self.connection_state = ConnectionState.DISABLED


@dataclass
class CursorHealth:
    """Cursor 상태 Health 정보"""
    enabled: bool = True
    current_state: str = "NOT_FOUND"  # ACTIVE / VISIBLE_NOT_ACTIVE / OCCLUDED / NOT_FOUND
    last_check_at: Optional[float] = None

    def update_state(self, state: str) -> None:
        """상태 업데이트"""
        self.current_state = state
        self.last_check_at = time.time()


@dataclass
class HealthManager:
    """전체 Health 정보 관리"""
    slack: SourceHealth = field(default_factory=SourceHealth)
    gmail: SourceHealth = field(default_factory=SourceHealth)
    claude: SourceHealth = field(default_factory=SourceHealth)
    cursor: CursorHealth = field(default_factory=CursorHealth)

    def get_slack_status_text(self) -> str:
        """Slack 상태 텍스트"""
        if not self.slack.enabled:
            return "비활성"
        if self.slack.connection_state == ConnectionState.CONNECTED:
            return "Connected"
        if self.slack.connection_state == ConnectionState.CONNECTING:
            return "Connecting"
        if self.slack.connection_state == ConnectionState.ERROR:
            return f"Error: {self.slack.last_error or 'Unknown'}"
        return "Unknown"

    def get_gmail_status_text(self) -> str:
        """Gmail 상태 텍스트"""
        if not self.gmail.enabled:
            return "비활성"
        if self.gmail.connection_state == ConnectionState.CONNECTED:
            return "OK"
        if self.gmail.connection_state == ConnectionState.ERROR:
            return f"Error: {self.gmail.last_error or 'Unknown'}"
        return "Unknown"

    def get_claude_status_text(self) -> str:
        """Claude 상태 텍스트"""
        if not self.claude.enabled:
            return "비활성"
        if self.claude.connection_state == ConnectionState.CONNECTED:
            return "Listening"
        if self.claude.connection_state == ConnectionState.CONNECTING:
            return "Starting"
        if self.claude.connection_state == ConnectionState.ERROR:
            return f"Error: {self.claude.last_error or 'Unknown'}"
        return "Unknown"

    def get_cursor_status_text(self) -> str:
        """Cursor 상태 텍스트"""
        if not self.cursor.enabled:
            return "비활성"
        return self.cursor.current_state
