# Notification/ui/settings_window.py
# -*- coding: utf-8 -*-
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.settings import AppSettings, save_settings


class SettingsWindow(QWidget):
    """설정 창"""
    def __init__(self, settings: AppSettings, on_save: callable):
        super().__init__()
        self.settings = settings
        self.on_save = on_save
        self.setWindowTitle("Notification - 설정")
        self.setMinimumSize(600, 500)

        layout = QVBoxLayout(self)

        # 탭 위젯
        tabs = QTabWidget()
        tabs.addTab(self._create_ui_tab(), "UI 설정")
        tabs.addTab(self._create_policy_tab(), "정책 설정")
        tabs.addTab(self._create_source_tab(), "소스 설정")
        tabs.addTab(self._create_about_tab(), "정보")
        layout.addWidget(tabs)

        # 버튼
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        save_btn = QPushButton("저장")
        save_btn.clicked.connect(self._save_settings)
        cancel_btn = QPushButton("취소")
        cancel_btn.clicked.connect(self.close)
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

    def _create_ui_tab(self) -> QWidget:
        """UI 설정 탭"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 중앙 팝업 설정
        ui_group = QGroupBox("중앙 팝업")
        ui_layout = QFormLayout(ui_group)
        
        self.center_duration = QSpinBox()
        self.center_duration.setRange(1000, 10000)
        self.center_duration.setSingleStep(500)
        self.center_duration.setSuffix(" ms")
        self.center_duration.setValue(self.settings.ui.center_duration_ms)
        ui_layout.addRow("표시 시간:", self.center_duration)

        # 토스트 설정
        toast_group = QGroupBox("우하단 토스트")
        toast_layout = QFormLayout(toast_group)

        self.toast_width = QSpinBox()
        self.toast_width.setRange(200, 800)
        self.toast_width.setSingleStep(10)
        self.toast_width.setSuffix(" px")
        self.toast_width.setValue(self.settings.ui.toast_width)
        toast_layout.addRow("너비:", self.toast_width)

        self.toast_height = QSpinBox()
        self.toast_height.setRange(80, 300)
        self.toast_height.setSingleStep(10)
        self.toast_height.setSuffix(" px")
        self.toast_height.setValue(self.settings.ui.toast_height)
        toast_layout.addRow("높이:", self.toast_height)

        self.toast_margin = QSpinBox()
        self.toast_margin.setRange(0, 100)
        self.toast_margin.setSingleStep(2)
        self.toast_margin.setSuffix(" px")
        self.toast_margin.setValue(self.settings.ui.toast_margin)
        toast_layout.addRow("여백:", self.toast_margin)

        self.font_size = QSpinBox()
        self.font_size.setRange(8, 20)
        self.font_size.setSingleStep(1)
        self.font_size.setSuffix(" pt")
        self.font_size.setValue(self.settings.ui.font_point_size)
        toast_layout.addRow("글꼴 크기:", self.font_size)

        layout.addWidget(ui_group)
        layout.addWidget(toast_group)
        layout.addStretch()

        return widget

    def _create_policy_tab(self) -> QWidget:
        """정책 설정 탭"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        info_label = QLabel(
            "Cursor 앱 상태에 따라 알림 표시 방식을 설정합니다.\n"
            "- NONE: 알림 표시 안 함\n"
            "- TOAST_ONLY: 우하단 토스트만 표시\n"
            "- NORMAL: 중앙 팝업 3초 → 우하단 토스트"
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("padding: 10px; background: #f0f0f0; border-radius: 5px;")
        layout.addWidget(info_label)

        # ACTIVE 정책
        active_group = QGroupBox("Cursor ACTIVE (활성 창)")
        active_layout = QFormLayout(active_group)
        self.policy_active = QComboBox()
        self.policy_active.addItems(["NONE", "TOAST_ONLY", "NORMAL"])
        self.policy_active.setCurrentText(self.settings.policy.policy_active)
        active_layout.addRow("정책:", self.policy_active)
        layout.addWidget(active_group)

        # VISIBLE_NOT_ACTIVE 정책
        visible_group = QGroupBox("Cursor VISIBLE_NOT_ACTIVE (보이지만 비활성)")
        visible_layout = QFormLayout(visible_group)
        self.policy_visible = QComboBox()
        self.policy_visible.addItems(["NONE", "TOAST_ONLY", "NORMAL"])
        self.policy_visible.setCurrentText(self.settings.policy.policy_visible_not_active)
        visible_layout.addRow("정책:", self.policy_visible)
        layout.addWidget(visible_group)

        # OCCLUDED 정책
        occluded_group = QGroupBox("Cursor OCCLUDED (가려짐)")
        occluded_layout = QFormLayout(occluded_group)
        self.policy_occluded = QComboBox()
        self.policy_occluded.addItems(["NONE", "TOAST_ONLY", "NORMAL"])
        self.policy_occluded.setCurrentText(self.settings.policy.policy_occluded)
        occluded_layout.addRow("정책:", self.policy_occluded)
        layout.addWidget(occluded_group)

        layout.addStretch()
        return widget

    def _create_source_tab(self) -> QWidget:
        """소스 설정 탭"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        info_label = QLabel(
            "각 알림 소스의 활성화 여부를 설정합니다.\n"
            "토큰 등 민감 정보는 .env 파일에서 직접 편집해야 합니다."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("padding: 10px; background: #fff3cd; border-radius: 5px;")
        layout.addWidget(info_label)

        # 소스 활성화
        source_group = QGroupBox("소스 활성화")
        source_layout = QFormLayout(source_group)

        self.enable_slack = QCheckBox()
        self.enable_slack.setChecked(self.settings.enable.slack)
        source_layout.addRow("Slack 활성화:", self.enable_slack)

        self.enable_gmail = QCheckBox()
        self.enable_gmail.setChecked(self.settings.enable.gmail)
        source_layout.addRow("Gmail 활성화:", self.enable_gmail)

        self.enable_cursor = QCheckBox()
        self.enable_cursor.setChecked(self.settings.enable.cursor_suppression)
        source_layout.addRow("Cursor 억제 로직 활성화:", self.enable_cursor)

        layout.addWidget(source_group)

        # 로그 레벨
        log_group = QGroupBox("로그")
        log_layout = QFormLayout(log_group)
        self.log_level = QComboBox()
        self.log_level.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        self.log_level.setCurrentText(self.settings.log_level)
        log_layout.addRow("로그 레벨:", self.log_level)
        layout.addWidget(log_group)

        # .env 파일 안내
        env_info = QLabel(
            "💡 토큰 설정:\n"
            "Slack과 Gmail 토큰은 .env 파일에서 설정해야 합니다.\n"
            "프로젝트 루트에 .env 파일을 만들고 다음 형식으로 입력하세요:\n\n"
            "SLACK_APP_TOKEN=xapp-...\n"
            "SLACK_BOT_TOKEN=xoxb-...\n"
            "GMAIL_CREDENTIALS_PATH=credentials.json\n"
            "GMAIL_TOKEN_PATH=token.json"
        )
        env_info.setWordWrap(True)
        env_info.setStyleSheet("padding: 10px; background: #e7f3ff; border-radius: 5px; font-family: monospace; font-size: 9pt;")
        layout.addWidget(env_info)

        layout.addStretch()
        return widget

    def _create_about_tab(self) -> QWidget:
        """정보 탭"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        about_text = QLabel(
            "<h2>Notification Agent</h2>"
            "<p>Slack 및 Gmail 알림을 받아 Cursor 창 상태에 따라 적절한 방식으로 표시하는 Windows 데스크톱 알림 에이전트입니다.</p>"
            "<h3>주요 기능</h3>"
            "<ul>"
            "<li>Slack 연동: Socket Mode를 통한 DM/멘션 메시지 수신</li>"
            "<li>Gmail 연동: Polling 방식으로 신규 메일 감지</li>"
            "<li>듀얼 모니터 지원: Cursor 창 상태 자동 감지</li>"
            "<li>알림 억제 정책: Cursor 상태에 따른 알림 표시 방식 제어</li>"
            "<li>중앙 팝업 → 토스트 전환: 3초 중앙 표시 후 우하단 토스트로 자동 전환</li>"
            "</ul>"
            "<h3>설정 파일</h3>"
            "<ul>"
            "<li><b>settings.json</b>: 런타임 설정 (이 창에서 편집 가능)</li>"
            "<li><b>.env</b>: 토큰 등 민감 정보 (직접 편집 필요)</li>"
            "</ul>"
        )
        about_text.setWordWrap(True)
        layout.addWidget(about_text)
        layout.addStretch()

        return widget

    def _save_settings(self) -> None:
        """설정 저장"""
        # UI 설정
        self.settings.ui.center_duration_ms = self.center_duration.value()
        self.settings.ui.toast_width = self.toast_width.value()
        self.settings.ui.toast_height = self.toast_height.value()
        self.settings.ui.toast_margin = self.toast_margin.value()
        self.settings.ui.font_point_size = self.font_size.value()

        # 정책 설정
        self.settings.policy.policy_active = self.policy_active.currentText()
        self.settings.policy.policy_visible_not_active = self.policy_visible.currentText()
        self.settings.policy.policy_occluded = self.policy_occluded.currentText()

        # 소스 활성화
        self.settings.enable.slack = self.enable_slack.isChecked()
        self.settings.enable.gmail = self.enable_gmail.isChecked()
        self.settings.enable.cursor_suppression = self.enable_cursor.isChecked()

        # 로그 레벨
        self.settings.log_level = self.log_level.currentText()

        # 저장
        save_settings(self.settings)
        self.on_save(self.settings)
        self.close()
