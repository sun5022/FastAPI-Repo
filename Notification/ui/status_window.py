# Notification/ui/status_window.py
# -*- coding: utf-8 -*-
from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.health import HealthManager


class StatusWindow(QWidget):
    """상태 창"""
    def __init__(self, health_manager: HealthManager):
        super().__init__()
        self.health_manager = health_manager
        self.setWindowTitle("Notification - 상태")
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)

        # 제목
        title = QLabel("소스 상태")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        # 상태 테이블
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["소스", "활성화", "연결 상태", "마지막 성공", "마지막 이벤트"])
        self.table.setColumnWidth(0, 100)
        self.table.setColumnWidth(1, 80)
        self.table.setColumnWidth(2, 150)
        self.table.setColumnWidth(3, 150)
        self.table.setColumnWidth(4, 150)
        layout.addWidget(self.table)

        # Cursor 상태
        cursor_layout = QHBoxLayout()
        cursor_layout.addWidget(QLabel("Cursor 상태:"))
        self.cursor_label = QLabel()
        cursor_layout.addWidget(self.cursor_label)
        cursor_layout.addStretch()
        layout.addLayout(cursor_layout)

        # 새로고침 버튼
        refresh_btn = QPushButton("새로고침")
        refresh_btn.clicked.connect(self._update_status)
        layout.addWidget(refresh_btn)

        # 자동 업데이트 타이머 (2초마다)
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self._update_status)
        self.update_timer.start(2000)

        self._update_status()

    def _update_status(self) -> None:
        """상태 업데이트"""
        self.table.setRowCount(3)

        # Slack
        slack = self.health_manager.slack
        self.table.setItem(0, 0, QTableWidgetItem("Slack"))
        self.table.setItem(0, 1, QTableWidgetItem("✓" if slack.enabled else "✗"))
        self.table.setItem(0, 2, QTableWidgetItem(slack.connection_state.value))
        self.table.setItem(0, 3, QTableWidgetItem(
            datetime.fromtimestamp(slack.last_ok_at).strftime("%Y-%m-%d %H:%M:%S")
            if slack.last_ok_at else "-"
        ))
        self.table.setItem(0, 4, QTableWidgetItem(
            datetime.fromtimestamp(slack.last_event_at).strftime("%Y-%m-%d %H:%M:%S")
            if slack.last_event_at else "-"
        ))

        # Gmail
        gmail = self.health_manager.gmail
        self.table.setItem(1, 0, QTableWidgetItem("Gmail"))
        self.table.setItem(1, 1, QTableWidgetItem("✓" if gmail.enabled else "✗"))
        self.table.setItem(1, 2, QTableWidgetItem(gmail.connection_state.value))
        self.table.setItem(1, 3, QTableWidgetItem(
            datetime.fromtimestamp(gmail.last_ok_at).strftime("%Y-%m-%d %H:%M:%S")
            if gmail.last_ok_at else "-"
        ))
        self.table.setItem(1, 4, QTableWidgetItem(
            datetime.fromtimestamp(gmail.last_event_at).strftime("%Y-%m-%d %H:%M:%S")
            if gmail.last_event_at else "-"
        ))

        # Claude
        claude = self.health_manager.claude
        self.table.setItem(2, 0, QTableWidgetItem("Claude"))
        self.table.setItem(2, 1, QTableWidgetItem("✓" if claude.enabled else "✗"))
        self.table.setItem(2, 2, QTableWidgetItem(claude.connection_state.value))
        self.table.setItem(2, 3, QTableWidgetItem(
            datetime.fromtimestamp(claude.last_ok_at).strftime("%Y-%m-%d %H:%M:%S")
            if claude.last_ok_at else "-"
        ))
        self.table.setItem(2, 4, QTableWidgetItem(
            datetime.fromtimestamp(claude.last_event_at).strftime("%Y-%m-%d %H:%M:%S")
            if claude.last_event_at else "-"
        ))

        # Cursor 상태
        cursor = self.health_manager.cursor
        self.cursor_label.setText(
            f"{cursor.current_state} (마지막 확인: "
            f"{datetime.fromtimestamp(cursor.last_check_at).strftime('%H:%M:%S') if cursor.last_check_at else '-'})"
        )

    def closeEvent(self, event) -> None:
        """창 닫기 시 타이머 정지"""
        self.update_timer.stop()
        event.accept()
