# Notification/ui/overlay.py
# -*- coding: utf-8 -*-
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget


@dataclass
class OverlayConfig:
    center_duration_ms: int = 3000
    toast_width: int = 420
    toast_height: int = 120
    toast_margin: int = 18
    font_point_size: int = 12


# 소스별 테두리 색상 정의 (불투명하게)
SOURCE_COLORS = {
    "CURSOR": "#0096FF",    # 파란색 (Cursor)
    "CLAUDE": "#FF8C00",    # 주황색 (Claude)
    "SLACK": "#7B68EE",     # 보라색 (Slack)
    "GMAIL": "#DB4437",     # 빨간색 (Gmail)
    "TEST": "#808080",      # 회색 (테스트)
    "DEFAULT": "#FFFFFF",   # 기본 흰색
}


class _BasePopup(QWidget):
    def __init__(self, text: str, config: OverlayConfig, source: str = ""):
        super().__init__(None)
        self.config = config
        self.source = source or ""
        self.border_color = QColor(SOURCE_COLORS.get(self.source.upper(), SOURCE_COLORS["DEFAULT"]))

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 20)  # 테두리 공간 확보
        layout.setSpacing(4)

        self.setStyleSheet("""
            QLabel {
                color: white;
                background: transparent;
            }
        """)

        # 텍스트를 두 줄로 분리 (타이틀 위, 메시지 아래)
        lines = text.split('\n', 1)

        if len(lines) == 2:
            # 타이틀 (위쪽, 더 크게)
            self.title_label = QLabel(lines[1])  # 두 번째 줄이 타이틀
            title_font = QFont()
            title_font.setPointSize(self.config.font_point_size + 2)
            title_font.setBold(True)
            self.title_label.setFont(title_font)
            self.title_label.setWordWrap(True)
            layout.addWidget(self.title_label)

            # 메시지 (아래쪽)
            self.label = QLabel(lines[0])  # 첫 번째 줄이 메시지
            msg_font = QFont()
            msg_font.setPointSize(self.config.font_point_size)
            self.label.setFont(msg_font)
            self.label.setStyleSheet("color: rgba(255, 255, 255, 180);")
            self.label.setWordWrap(True)
            layout.addWidget(self.label)
        else:
            # 한 줄만 있는 경우
            self.label = QLabel(text)
            font = QFont()
            font.setPointSize(self.config.font_point_size)
            font.setBold(True)
            self.label.setFont(font)
            self.label.setWordWrap(True)
            layout.addWidget(self.label)

    def set_text(self, text: str) -> None:
        self.label.setText(text)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 배경 그리기
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(30, 30, 30, 245))
        painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 12, 12)

        # 테두리 그리기
        pen = QPen(self.border_color, 4)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 12, 12)

        painter.end()


class CenterPopup(_BasePopup):
    def __init__(
        self,
        text: str,
        config: OverlayConfig,
        on_timeout: Callable[[], None],
        source: str = "",
        on_click: Optional[Callable[[str], None]] = None,
    ):
        super().__init__(text, config, source=source)
        self.on_timeout = on_timeout
        self.on_click = on_click

        self.resize(520, 160)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._handle_timeout)

    def show_center(self) -> None:
        self._move_to_center()
        self.show()
        self.raise_()
        self.activateWindow()
        self.timer.start(self.config.center_duration_ms)

    def _move_to_center(self) -> None:
        screen = QApplication.primaryScreen()
        geo = screen.availableGeometry()
        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + (geo.height() - self.height()) // 2
        self.move(x, y)

    def mousePressEvent(self, event):
        self.timer.stop()
        if self.on_click and self.source:
            self.on_click(self.source)
        self.close()
        super().mousePressEvent(event)

    def _handle_timeout(self):
        self.close()
        self.on_timeout()


class ToastPopup(_BasePopup):
    def __init__(
        self,
        text: str,
        config: OverlayConfig,
        source: str = "",
        on_click: Optional[Callable[[str], None]] = None,
    ):
        super().__init__(text, config, source=source)
        self.on_click = on_click
        self.resize(self.config.toast_width, self.config.toast_height)

    def show_bottom_right(self) -> None:
        self._move_to_bottom_right()
        self.show()
        self.raise_()
        self.activateWindow()

    def _move_to_bottom_right(self) -> None:
        screen = QApplication.primaryScreen()
        geo = screen.availableGeometry()
        x = geo.x() + geo.width() - self.width() - self.config.toast_margin
        y = geo.y() + geo.height() - self.height() - self.config.toast_margin
        self.move(x, y)

    def mousePressEvent(self, event):
        if self.on_click and self.source:
            self.on_click(self.source)
        self.close()
        super().mousePressEvent(event)


class OverlayController:
    """
    큐에서 들어온 메시지를 순차 처리:
    - 중앙 3초 표시
    - 무반응이면 토스트로 전환
    - 토스트/중앙 클릭 시 on_notification_click(source) 호출 후 종료
    """
    def __init__(self, config: OverlayConfig, on_notification_click: Optional[Callable[[str], None]] = None):
        self.config = config
        self.on_notification_click = on_notification_click
        self._center: Optional[CenterPopup] = None
        self._toast: Optional[ToastPopup] = None
        self._busy: bool = False
        self._current_text: str = ""
        self._current_source: str = ""

    def is_busy(self) -> bool:
        return self._busy

    def show_normal(self, text: str, source: str = "") -> None:
        try:
            if self._busy:
                return
            self._busy = True
            self._current_text = text
            self._current_source = source

            def to_toast():
                try:
                    self._center = None
                    self._toast = ToastPopup(
                        self._current_text,
                        self.config,
                        source=self._current_source,
                        on_click=self.on_notification_click,
                    )
                    self._toast.destroyed.connect(self._clear_busy)
                    self._toast.show_bottom_right()
                except Exception as e:
                    import logging
                    logging.getLogger("Notification").error(f"Error in to_toast: {e}", exc_info=True)
                    self._clear_busy()

            self._center = CenterPopup(
                text,
                self.config,
                on_timeout=to_toast,
                source=self._current_source,
                on_click=self.on_notification_click,
            )
            self._center.destroyed.connect(self._on_center_destroyed)
            self._center.show_center()
        except Exception as e:
            import logging
            logging.getLogger("Notification").error(f"Error in show_normal: {e}", exc_info=True)
            self._clear_busy()

    def show_toast_only(self, text: str, source: str = "") -> None:
        try:
            if self._busy:
                return
            self._busy = True
            self._current_text = text
            self._current_source = source
            self._toast = ToastPopup(
                text,
                self.config,
                source=self._current_source,
                on_click=self.on_notification_click,
            )
            self._toast.destroyed.connect(self._clear_busy)
            self._toast.show_bottom_right()
        except Exception as e:
            import logging
            logging.getLogger("Notification").error(f"Error in show_toast_only: {e}", exc_info=True)
            self._clear_busy()

    def show_none(self, _text: str) -> None:
        # 알림 억제 정책: 아무 것도 띄우지 않음
        self._busy = False
        self._current_text = ""

    def _on_center_destroyed(self):
        # 중앙 클릭으로 닫힌 경우: 토스트로 전환하지 않고 종료
        # (요구사항: 중앙 클릭 시 확인=즉시 종료)
        self._center = None
        # 토스트가 없는 상태면 busy 해제
        if self._toast is None:
            self._clear_busy()

    def _clear_busy(self):
        self._busy = False
        self._current_text = ""
        self._current_source = ""
        self._center = None
        self._toast = None
