# Notification/ui/tray.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import os
from typing import Callable, Optional

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from core.health import HealthManager

# 앱/트레이 공통 아이콘: ui/tray_icon.ico 가 있으면 사용, 없으면 기본(알림 느낌 아이콘)
def get_app_icon() -> QIcon:
    """알림센터(트레이)·창·작업 표시줄에 공통으로 사용할 아이콘 반환"""
    base = getattr(os, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    custom = os.path.join(base, "ui", "tray_icon.ico")
    if os.path.isfile(custom):
        return QIcon(custom)
    return QApplication.style().standardIcon(QApplication.style().StandardPixmap.SP_MessageBoxInformation)


def _get_tray_icon() -> QIcon:
    """트레이 전용 (get_app_icon과 동일)"""
    return get_app_icon()


class TrayController:
    """시스템 트레이 컨트롤러"""
    def __init__(
        self,
        health_manager: HealthManager,
        get_current_policy: Callable[[], dict[str, str]],  # {"ACTIVE": "NONE", ...}
        on_open_settings: Callable[[], None],
        on_open_status: Callable[[], None],
        on_open_logs: Callable[[], None],
        on_toggle_slack: Callable[[], None],
        on_toggle_gmail: Callable[[], None],
        on_toggle_claude: Callable[[], None],
        on_toggle_cursor: Callable[[], None],
        on_policy_change: Callable[[str, str], None],  # (state, policy)
        on_exit: Callable[[], None],
    ):
        self.health_manager = health_manager
        self.get_current_policy = get_current_policy
        self.on_open_settings = on_open_settings
        self.on_open_status = on_open_status
        self.on_open_logs = on_open_logs
        self.on_toggle_slack = on_toggle_slack
        self.on_toggle_gmail = on_toggle_gmail
        self.on_toggle_claude = on_toggle_claude
        self.on_toggle_cursor = on_toggle_cursor
        self.on_policy_change = on_policy_change
        self.on_test_notification = None  # 나중에 설정
        self.on_exit = on_exit

        # 트레이 아이콘 생성 (ui/tray_icon.ico 있으면 사용, 없으면 SP_MessageBoxInformation)
        self.tray = QSystemTrayIcon()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.setIcon(_get_tray_icon())
        self.tray.setToolTip("Notification Agent")

        # 메뉴 생성
        self.menu = QMenu()
        self._build_menu()

        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_tray_activated)

        # 상태 업데이트 타이머 (5초마다)
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self._update_menu)
        self.update_timer.start(5000)

    def _build_menu(self) -> None:
        """메뉴 구성"""
        self.menu.clear()

        # 상태 요약 섹션
        status_menu = self.menu.addMenu("상태")
        status_menu.addAction(f"Slack: {self.health_manager.get_slack_status_text()}").setEnabled(False)
        status_menu.addAction(f"Gmail: {self.health_manager.get_gmail_status_text()}").setEnabled(False)
        status_menu.addAction(f"Claude: {self.health_manager.get_claude_status_text()}").setEnabled(False)
        status_menu.addAction(f"Cursor: {self.health_manager.get_cursor_status_text()}").setEnabled(False)
        self.menu.addSeparator()

        # 토글 메뉴
        toggle_menu = self.menu.addMenu("토글")
        self.slack_toggle = toggle_menu.addAction(
            "✓ Enable Slack" if self.health_manager.slack.enabled else "Enable Slack"
        )
        self.slack_toggle.triggered.connect(self.on_toggle_slack)

        self.gmail_toggle = toggle_menu.addAction(
            "✓ Enable Gmail" if self.health_manager.gmail.enabled else "Enable Gmail"
        )
        self.gmail_toggle.triggered.connect(self.on_toggle_gmail)

        self.claude_toggle = toggle_menu.addAction(
            "✓ Enable Claude" if self.health_manager.claude.enabled else "Enable Claude"
        )
        self.claude_toggle.triggered.connect(self.on_toggle_claude)

        self.cursor_toggle = toggle_menu.addAction(
            "✓ Enable Cursor Suppression" if self.health_manager.cursor.enabled else "Enable Cursor Suppression"
        )
        self.cursor_toggle.triggered.connect(self.on_toggle_cursor)
        self.menu.addSeparator()

        # 정책 설정 서브메뉴
        policy_menu = self.menu.addMenu("정책 설정")
        
        # 현재 정책 가져오기
        current_policy = self.get_current_policy()
        
        active_menu = policy_menu.addMenu("Cursor ACTIVE")
        active_policy = current_policy.get("ACTIVE", "NONE")
        active_none = active_menu.addAction("✓ NONE" if active_policy == "NONE" else "NONE")
        active_toast = active_menu.addAction("✓ TOAST_ONLY" if active_policy == "TOAST_ONLY" else "TOAST_ONLY")
        active_normal = active_menu.addAction("✓ NORMAL" if active_policy == "NORMAL" else "NORMAL")
        active_none.triggered.connect(lambda: self.on_policy_change("ACTIVE", "NONE"))
        active_toast.triggered.connect(lambda: self.on_policy_change("ACTIVE", "TOAST_ONLY"))
        active_normal.triggered.connect(lambda: self.on_policy_change("ACTIVE", "NORMAL"))

        visible_menu = policy_menu.addMenu("Cursor VISIBLE_NOT_ACTIVE")
        visible_policy = current_policy.get("VISIBLE_NOT_ACTIVE", "TOAST_ONLY")
        visible_none = visible_menu.addAction("✓ NONE" if visible_policy == "NONE" else "NONE")
        visible_toast = visible_menu.addAction("✓ TOAST_ONLY" if visible_policy == "TOAST_ONLY" else "TOAST_ONLY")
        visible_normal = visible_menu.addAction("✓ NORMAL" if visible_policy == "NORMAL" else "NORMAL")
        visible_none.triggered.connect(lambda: self.on_policy_change("VISIBLE_NOT_ACTIVE", "NONE"))
        visible_toast.triggered.connect(lambda: self.on_policy_change("VISIBLE_NOT_ACTIVE", "TOAST_ONLY"))
        visible_normal.triggered.connect(lambda: self.on_policy_change("VISIBLE_NOT_ACTIVE", "NORMAL"))

        occluded_menu = policy_menu.addMenu("Cursor OCCLUDED")
        occluded_policy = current_policy.get("OCCLUDED", "NORMAL")
        occluded_none = occluded_menu.addAction("✓ NONE" if occluded_policy == "NONE" else "NONE")
        occluded_toast = occluded_menu.addAction("✓ TOAST_ONLY" if occluded_policy == "TOAST_ONLY" else "TOAST_ONLY")
        occluded_normal = occluded_menu.addAction("✓ NORMAL" if occluded_policy == "NORMAL" else "NORMAL")
        occluded_none.triggered.connect(lambda: self.on_policy_change("OCCLUDED", "NONE"))
        occluded_toast.triggered.connect(lambda: self.on_policy_change("OCCLUDED", "TOAST_ONLY"))
        occluded_normal.triggered.connect(lambda: self.on_policy_change("OCCLUDED", "NORMAL"))

        self.menu.addSeparator()

        # 기타 메뉴
        self.menu.addAction("설정").triggered.connect(self.on_open_settings)
        self.menu.addAction("상태 창 열기").triggered.connect(self.on_open_status)
        self.menu.addAction("로그 보기").triggered.connect(self.on_open_logs)
        if self.on_test_notification:
            self.menu.addSeparator()
            self.menu.addAction("테스트 알림").triggered.connect(self.on_test_notification)
        self.menu.addSeparator()
        self.menu.addAction("종료").triggered.connect(self.on_exit)

    def _update_menu(self) -> None:
        """메뉴 상태 업데이트"""
        self._build_menu()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        """트레이 아이콘 클릭 처리"""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.on_open_status()

    def show(self) -> None:
        """트레이 아이콘 표시"""
        self.tray.show()

    def hide(self) -> None:
        """트레이 아이콘 숨김"""
        self.tray.hide()

    def set_test_notification_callback(self, callback: Callable[[], None]) -> None:
        """테스트 알림 콜백 설정"""
        self.on_test_notification = callback
