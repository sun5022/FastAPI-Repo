# Notification/main.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from typing import Optional

# 단일 인스턴스 체크 (Windows: named mutex)
def _acquire_single_instance() -> bool:
    """이미 다른 인스턴스가 실행 중이면 False, 이번이 첫 실행이면 True"""
    if sys.platform != "win32":
        return True
    try:
        import win32event
        import win32api
        _MUTEX_NAME = "Global\\NotificationApp.SingleInstance"
        mutex = win32event.CreateMutex(None, False, _MUTEX_NAME)
        if win32api.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return False
        return True
    except Exception:
        return True  # 오류 시 중복 방지 포기하고 실행

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from core.config import load_tokens, TargetConfig
from core.health import ConnectionState, HealthManager
from core.queue import NotifyEvent, NotifyQueue
from core.settings import load_settings, save_settings, AppSettings
from core.window_state import WindowState, get_window_state_for_process, bring_process_windows_to_front
from sources.claude_source import ClaudeSource
from sources.gmail_source import GmailSource
from sources.slack_source import SlackSource
from ui.log_window import LogWindow
from ui.overlay import OverlayConfig, OverlayController
from ui.settings_window import SettingsWindow
from ui.status_window import StatusWindow
from ui.tray import TrayController, get_app_icon


def _policy_to_mode(policy: str) -> str:
    policy = (policy or "").strip().upper()
    if policy in ("NONE", "TOAST_ONLY", "NORMAL"):
        return policy
    return "NORMAL"


class NotificationApp:
    """메인 애플리케이션 클래스"""
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)  # 모든 창이 닫혀도 종료하지 않음
        # 알림센터(트레이)와 동일한 아이콘을 창·작업 표시줄에 적용
        self.app.setWindowIcon(get_app_icon())

        # 설정 로드
        self.settings = load_settings()
        self.slack_tokens, self.gmail_tokens, self.target_config = load_tokens()

        # 로깅 설정 (파일과 콘솔 모두)
        log_format = "%(asctime)s [%(levelname)s] %(message)s"
        log_level = getattr(logging, self.settings.log_level, logging.INFO)
        
        # 파일 핸들러 추가
        file_handler = logging.FileHandler("notification.log", encoding="utf-8")
        file_handler.setLevel(log_level)
        file_handler.setFormatter(logging.Formatter(log_format))
        
        # 콘솔 핸들러
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        console_handler.setFormatter(logging.Formatter(log_format))
        
        # 루트 로거 설정
        root_logger = logging.getLogger()
        root_logger.setLevel(log_level)
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
        
        self.logger = logging.getLogger("Notification")

        # Health 관리
        self.health_manager = HealthManager()
        self.health_manager.slack.set_enabled(self.settings.enable.slack)
        self.health_manager.gmail.set_enabled(self.settings.enable.gmail)
        self.health_manager.claude.set_enabled(self.settings.enable.claude)
        self.health_manager.cursor.enabled = self.settings.enable.cursor_suppression

        # UI 컴포넌트
        overlay_config = OverlayConfig(
            center_duration_ms=self.settings.ui.center_duration_ms,
            toast_width=self.settings.ui.toast_width,
            toast_height=self.settings.ui.toast_height,
            toast_margin=self.settings.ui.toast_margin,
            font_point_size=self.settings.ui.font_point_size,
        )
        self.overlay = OverlayController(
            overlay_config,
            on_notification_click=self._on_notification_click,
        )
        self.notify_queue = NotifyQueue(dedup_window_seconds=10)

        # 소스
        self.slack_source: Optional[SlackSource] = None
        self.gmail_source: Optional[GmailSource] = None
        self.claude_source: Optional[ClaudeSource] = None

        # UI 창
        self.status_window: Optional[StatusWindow] = None
        self.log_window: Optional[LogWindow] = None
        self.settings_window: Optional[SettingsWindow] = None

        # 트레이
        self.tray = TrayController(
            health_manager=self.health_manager,
            get_current_policy=self._get_current_policy,
            on_open_settings=self._open_settings_window,
            on_open_status=self._open_status_window,
            on_open_logs=self._open_log_window,
            on_toggle_slack=self._toggle_slack,
            on_toggle_gmail=self._toggle_gmail,
            on_toggle_claude=self._toggle_claude,
            on_toggle_cursor=self._toggle_cursor,
            on_policy_change=self._change_policy,
            on_exit=self._exit_app,
        )
        self.tray.set_test_notification_callback(self._test_notification)

        # 타이머
        self.ui_timer = QTimer()
        self.ui_timer.setInterval(150)
        self.ui_timer.timeout.connect(self._ui_tick)
        self.ui_timer.start()

        self.cursor_check_timer = QTimer()
        self.cursor_check_timer.setInterval(1000)  # 1초마다 Cursor 상태 확인
        self.cursor_check_timer.timeout.connect(self._check_cursor_state)
        self.cursor_check_timer.start()

    def _push_event(self, source: str, text: str, dedup_key: str) -> None:
        """이벤트 큐에 추가"""
        self.logger.debug(f"[_push_event] source={source}, text={text}, dedup_key={dedup_key}")

        # 소스가 활성화되어 있는지 확인
        if source == "SLACK" and not self.health_manager.slack.enabled:
            self.logger.debug(f"[_push_event] SLACK 비활성화 상태, 이벤트 무시")
            return
        if source == "GMAIL" and not self.health_manager.gmail.enabled:
            self.logger.debug(f"[_push_event] GMAIL 비활성화 상태, 이벤트 무시")
            return
        # CURSOR와 CLAUDE 모두 claude 설정을 따름
        if source in ("CLAUDE", "CURSOR") and not self.health_manager.claude.enabled:
            self.logger.debug(f"[_push_event] {source} 비활성화 상태, 이벤트 무시")
            return

        self.notify_queue.put(
            NotifyEvent(
                source=source,
                text=text,
                dedup_key=dedup_key,
                created_at=time.time(),
            )
        )
        self.logger.debug(f"[_push_event] 이벤트 큐에 추가됨: {source}")

        # Health 업데이트
        if source == "SLACK":
            self.health_manager.slack.update_event()
        elif source == "GMAIL":
            self.health_manager.gmail.update_event()
        elif source in ("CLAUDE", "CURSOR"):
            self.health_manager.claude.update_event()

    def _check_cursor_state(self) -> None:
        """Cursor 상태 확인 및 업데이트"""
        try:
            if not self.health_manager.cursor.enabled:
                return

            prev_state = self.health_manager.cursor.current_state
            state = get_window_state_for_process(self.target_config.cursor_process_names)
            self.health_manager.cursor.update_state(state)

            # 상태 변경 시에만 로그 기록
            if prev_state != state:
                self.logger.debug(f"[Cursor 상태 변경] {prev_state} -> {state}")
        except Exception as e:
            self.logger.error(f"Error in _check_cursor_state: {e}", exc_info=True)

    def _on_notification_click(self, source: str) -> None:
        """알림(중앙/토스트) 클릭 시: CLAUDE면 Cursor 창을 앞으로 띄움"""
        if source != "CLAUDE":
            return
        try:
            if bring_process_windows_to_front(self.target_config.cursor_process_names):
                self.logger.info("클로드 알림 클릭 → Cursor 창을 앞으로 띄움")
            else:
                self.logger.debug("Cursor 창을 찾지 못함")
        except Exception as e:
            self.logger.error(f"_on_notification_click: {e}", exc_info=True)

    def _choose_display_mode(self) -> str:
        """Cursor 상태에 따라 표시 모드 결정"""
        if not self.health_manager.cursor.enabled:
            return "NORMAL"

        state = self.health_manager.cursor.current_state
        if state == WindowState.ACTIVE:
            return _policy_to_mode(self.settings.policy.policy_active)
        if state == WindowState.VISIBLE_NOT_ACTIVE:
            return _policy_to_mode(self.settings.policy.policy_visible_not_active)
        if state == WindowState.OCCLUDED:
            return _policy_to_mode(self.settings.policy.policy_occluded)
        return "NORMAL"

    def _ui_tick(self) -> None:
        """UI 틱 (알림 처리)"""
        try:
            if self.overlay.is_busy():
                return

            event = self.notify_queue.get_nowait()
            if not event:
                return

            cursor_state = self.health_manager.cursor.current_state
            mode = self._choose_display_mode()
            self.logger.debug(f"[_ui_tick] Event: source={event.source}, cursor_state={cursor_state}, mode={mode}")

            if mode == "NONE":
                self.logger.info(f"[억제됨] ({event.source}) {event.text} | cursor_state={cursor_state}")
                self.overlay.show_none(event.text)
                return

            if mode == "TOAST_ONLY":
                self.logger.info(f"[토스트] ({event.source}) {event.text} | cursor_state={cursor_state}")
                self.overlay.show_toast_only(event.text, source=event.source)
                return

            self.logger.info(f"[중앙+토스트] ({event.source}) {event.text} | cursor_state={cursor_state}")
            self.overlay.show_normal(event.text, source=event.source)
        except Exception as e:
            self.logger.error(f"Error in _ui_tick: {e}", exc_info=True)

    def _start_slack(self) -> None:
        """Slack 소스 시작"""
        if self.slack_source:
            return

        if not self.slack_tokens.app_token or not self.slack_tokens.bot_token:
            self.health_manager.slack.update_error("토큰이 없습니다")
            return

        self.health_manager.slack.update_connecting()
        self.logger.info("Slack source starting (Socket Mode)...")

        try:
            def on_slack_status(status: str, error: Optional[str]) -> None:
                if status == "CONNECTED":
                    self.health_manager.slack.update_ok()
                elif status == "CONNECTING":
                    self.health_manager.slack.update_connecting()
                elif status == "ERROR":
                    self.health_manager.slack.update_error(error or "Unknown error")

            self.slack_source = SlackSource(
                app_token=self.slack_tokens.app_token,
                bot_token=self.slack_tokens.bot_token,
                allowed_channel_ids=self.slack_tokens.allowed_channel_ids,
                on_message=self._push_event,
                on_status_change=on_slack_status,
            )
            self.slack_source.start()
            self.logger.info("Slack source started.")
        except Exception as e:
            self.health_manager.slack.update_error(str(e))
            self.logger.error(f"Slack source start failed: {e}")

    def _stop_slack(self) -> None:
        """Slack 소스 중지"""
        if self.slack_source:
            self.slack_source.stop()
            self.slack_source = None
        self.health_manager.slack.set_enabled(False)

    def _start_gmail(self) -> None:
        """Gmail 소스 시작"""
        if self.gmail_source:
            return

        self.logger.info("Gmail source starting (Polling)...")

        try:
            def on_gmail_status(status: str, error: Optional[str]) -> None:
                if status == "OK":
                    self.health_manager.gmail.update_ok()
                elif status == "ERROR":
                    self.health_manager.gmail.update_error(error or "Unknown error")

            self.gmail_source = GmailSource(
                credentials_path=self.gmail_tokens.credentials_path,
                token_path=self.gmail_tokens.token_path,
                poll_seconds=self.gmail_tokens.poll_seconds,
                label_ids=self.gmail_tokens.label_ids,
                on_message=self._push_event,
                on_status_change=on_gmail_status,
            )
            self.gmail_source.start()
            self.logger.info("Gmail source started.")
        except Exception as e:
            self.health_manager.gmail.update_error(str(e))
            self.logger.error(f"Gmail source start failed: {e}")

    def _stop_gmail(self) -> None:
        """Gmail 소스 중지"""
        if self.gmail_source:
            self.gmail_source.stop()
            self.gmail_source = None
        self.health_manager.gmail.set_enabled(False)

    def _toggle_slack(self) -> None:
        """Slack 토글"""
        enabled = not self.health_manager.slack.enabled
        self.health_manager.slack.set_enabled(enabled)
        self.settings.enable.slack = enabled
        save_settings(self.settings)

        if enabled:
            self._start_slack()
        else:
            self._stop_slack()

    def _toggle_gmail(self) -> None:
        """Gmail 토글"""
        enabled = not self.health_manager.gmail.enabled
        self.health_manager.gmail.set_enabled(enabled)
        self.settings.enable.gmail = enabled
        save_settings(self.settings)

        if enabled:
            self._start_gmail()
        else:
            self._stop_gmail()

    def _start_claude(self) -> None:
        """Claude 소스 시작"""
        if self.claude_source:
            return

        self.logger.info("Claude source starting (HTTP Server)...")

        try:
            def on_claude_status(status: str, error: Optional[str]) -> None:
                if status == "CONNECTED":
                    self.health_manager.claude.update_ok()
                elif status == "CONNECTING":
                    self.health_manager.claude.update_connecting()
                elif status == "ERROR":
                    self.health_manager.claude.update_error(error or "Unknown error")
                elif status == "DISABLED":
                    self.health_manager.claude.set_enabled(False)

            self.claude_source = ClaudeSource(
                port=5001,
                on_message=self._push_event,
                on_status_change=on_claude_status,
            )
            self.claude_source.start()
            self.logger.info("Claude source started.")
        except Exception as e:
            self.health_manager.claude.update_error(str(e))
            self.logger.error(f"Claude source start failed: {e}")

    def _stop_claude(self) -> None:
        """Claude 소스 중지"""
        if self.claude_source:
            self.claude_source.stop()
            self.claude_source = None
        self.health_manager.claude.set_enabled(False)

    def _toggle_claude(self) -> None:
        """Claude 토글"""
        enabled = not self.health_manager.claude.enabled
        self.health_manager.claude.set_enabled(enabled)
        self.settings.enable.claude = enabled
        save_settings(self.settings)

        if enabled:
            self._start_claude()
        else:
            self._stop_claude()

    def _toggle_cursor(self) -> None:
        """Cursor 억제 로직 토글"""
        enabled = not self.health_manager.cursor.enabled
        self.health_manager.cursor.enabled = enabled
        self.settings.enable.cursor_suppression = enabled
        save_settings(self.settings)

    def _get_current_policy(self) -> dict[str, str]:
        """현재 정책 반환"""
        return {
            "ACTIVE": self.settings.policy.policy_active,
            "VISIBLE_NOT_ACTIVE": self.settings.policy.policy_visible_not_active,
            "OCCLUDED": self.settings.policy.policy_occluded,
        }

    def _change_policy(self, state: str, policy: str) -> None:
        """정책 변경"""
        if state == "ACTIVE":
            self.settings.policy.policy_active = policy
        elif state == "VISIBLE_NOT_ACTIVE":
            self.settings.policy.policy_visible_not_active = policy
        elif state == "OCCLUDED":
            self.settings.policy.policy_occluded = policy
        save_settings(self.settings)
        self.logger.info(f"정책 변경: {state} = {policy}")

    def _open_status_window(self) -> None:
        """상태 창 열기"""
        if self.status_window is None or not self.status_window.isVisible():
            self.status_window = StatusWindow(self.health_manager)
        self.status_window.show()
        self.status_window.raise_()
        self.status_window.activateWindow()

    def _open_log_window(self) -> None:
        """로그 창 열기"""
        if self.log_window is None or not self.log_window.isVisible():
            self.log_window = LogWindow()
        self.log_window.show()
        self.log_window.raise_()
        self.log_window.activateWindow()

    def _test_notification(self) -> None:
        """테스트 알림 전송"""
        self.logger.info("테스트 알림을 전송합니다...")
        self._push_event("TEST", "테스트 알림입니다.\n중앙 3초 후 우하단으로 전환됩니다.", f"test:{time.time()}")

    def _open_settings_window(self) -> None:
        """설정 창 열기"""
        if self.settings_window is None or not self.settings_window.isVisible():
            self.settings_window = SettingsWindow(
                settings=self.settings,
                on_save=self._on_settings_saved,
            )
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def _on_settings_saved(self, new_settings: AppSettings) -> None:
        """설정 저장 후 콜백"""
        self.settings = new_settings

        # UI 설정 반영
        overlay_config = OverlayConfig(
            center_duration_ms=self.settings.ui.center_duration_ms,
            toast_width=self.settings.ui.toast_width,
            toast_height=self.settings.ui.toast_height,
            toast_margin=self.settings.ui.toast_margin,
            font_point_size=self.settings.ui.font_point_size,
        )
        self.overlay = OverlayController(overlay_config)

        # 소스 활성화 상태 반영
        if self.settings.enable.slack != self.health_manager.slack.enabled:
            self._toggle_slack()
        if self.settings.enable.gmail != self.health_manager.gmail.enabled:
            self._toggle_gmail()
        if self.settings.enable.claude != self.health_manager.claude.enabled:
            self._toggle_claude()
        if self.settings.enable.cursor_suppression != self.health_manager.cursor.enabled:
            self._toggle_cursor()

        # 로그 레벨 변경
        logging.getLogger("Notification").setLevel(getattr(logging, self.settings.log_level, logging.INFO))

        self.logger.info("설정이 저장되었습니다.")

    def _exit_app(self) -> None:
        """애플리케이션 종료"""
        try:
            self.logger.info("프로그램을 종료합니다...")
            if self.slack_source:
                self._stop_slack()
            if self.gmail_source:
                self._stop_gmail()
            if self.claude_source:
                self._stop_claude()
            # 트레이 아이콘 제거
            if hasattr(self, 'tray'):
                self.tray.hide()
            # 모든 창 닫기
            if self.status_window:
                self.status_window.close()
            if self.log_window:
                self.log_window.close()
            if self.settings_window:
                self.settings_window.close()
            self.app.quit()
        except Exception as e:
            self.logger.error(f"Error in _exit_app: {e}", exc_info=True)
            self.app.quit()

    def start(self) -> None:
        """애플리케이션 시작"""
        # 트레이 표시 (시스템 트레이가 사용 가능한 경우)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        else:
            self.logger.warning("시스템 트레이를 사용할 수 없습니다. 상태 창을 열어주세요.")
            self._open_status_window()

        # 설정에 따라 소스 시작
        if self.settings.enable.slack:
            self._start_slack()
        if self.settings.enable.gmail:
            self._start_gmail()
        if self.settings.enable.claude:
            self._start_claude()

        self.logger.info("=" * 60)
        self.logger.info("Notification 프로그램이 시작되었습니다.")
        self.logger.info(f"Slack: {'활성' if self.settings.enable.slack else '비활성'}")
        self.logger.info(f"Gmail: {'활성' if self.settings.enable.gmail else '비활성'}")
        self.logger.info(f"Claude: {'활성' if self.settings.enable.claude else '비활성'}")
        self.logger.info("트레이 아이콘을 우클릭하여 설정을 변경할 수 있습니다.")
        self.logger.info("=" * 60)

        # Ctrl+C 처리
        def signal_handler(sig, frame):
            self._exit_app()
            sys.exit(0)

        if sys.platform != 'win32':
            signal.signal(signal.SIGINT, signal_handler)
            if hasattr(signal, 'SIGTERM'):
                signal.signal(signal.SIGTERM, signal_handler)

        try:
            self.app.exec()
        except KeyboardInterrupt:
            self._exit_app()
        except Exception as e:
            self.logger.critical(f"Fatal error in app.exec(): {e}", exc_info=True)
            self._exit_app()
            raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="UI 동작 테스트(이벤트 시뮬레이션)")
    args = parser.parse_args()

    # 이미 실행 중이면 추가 인스턴스 시작하지 않음
    if not _acquire_single_instance():
        print("Notification이 이미 실행 중입니다. 트레이 아이콘을 확인하세요.")
        sys.exit(0)

    try:
        app = NotificationApp()

        # 테스트 모드
        if args.test:
            app.logger.info("Test mode enabled. Pushing a test event...")
            app._push_event("TEST", "테스트 알림입니다.\n중앙 3초 후 우하단으로 전환됩니다.", "test:1")

        app.start()
    except Exception as e:
        import traceback
        error_msg = f"Fatal error: {e}\n{traceback.format_exc()}"
        print(error_msg)
        # 로그 파일에 기록 시도
        try:
            with open("error.log", "a", encoding="utf-8") as f:
                f.write(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n{error_msg}\n")
        except:
            pass
        raise


if __name__ == "__main__":
    main()
