# Notification/ui/log_window.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPlainTextEdit, QPushButton, QVBoxLayout, QWidget


class LogHandler(logging.Handler):
    """Qt 로그 핸들러"""
    def __init__(self, text_widget: QPlainTextEdit):
        super().__init__()
        self.text_widget = text_widget

    def emit(self, record):
        msg = self.format(record)
        self.text_widget.appendPlainText(msg)


class LogWindow(QWidget):
    """로그 창"""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Notification - 로그")
        self.setMinimumSize(800, 500)

        layout = QVBoxLayout(self)

        # 로그 텍스트 영역
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFontFamily("Consolas")
        self.log_text.setFontPointSize(9)
        layout.addWidget(self.log_text)

        # 지우기 버튼
        clear_btn = QPushButton("로그 지우기")
        clear_btn.clicked.connect(self.log_text.clear)
        layout.addWidget(clear_btn)

        # 로거에 핸들러 추가
        self.handler = LogHandler(self.log_text)
        self.handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger = logging.getLogger("Notification")
        logger.addHandler(self.handler)

    def closeEvent(self, event) -> None:
        """창 닫기 시 핸들러 제거"""
        logger = logging.getLogger("Notification")
        logger.removeHandler(self.handler)
        event.accept()
