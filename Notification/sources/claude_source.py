# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Callable, Optional


class ClaudeRequestHandler(BaseHTTPRequestHandler):
    """HTTP 요청 핸들러"""
    def __init__(self, on_message_callback: Callable[[str, str, str], None], *args, **kwargs):
        self.on_message = on_message_callback
        super().__init__(*args, **kwargs)

    def do_GET(self):
        """GET 요청 처리"""
        if self.path == "/claude_done" or self.path == "/claude_done/":
            self._handle_claude_done()
        elif self.path == "/health":
            self._handle_health()
        else:
            self._send_response(404, {"error": "Not found"})

    def do_POST(self):
        """POST 요청 처리"""
        if self.path == "/claude_done" or self.path == "/claude_done/":
            self._handle_claude_done()
        else:
            self._send_response(404, {"error": "Not found"})

    def _handle_claude_done(self):
        """클로드 작업 완료 처리"""
        try:
            # 요청 본문 읽기 (있으면)
            content_length = int(self.headers.get("Content-Length", 0))
            body = ""
            if content_length > 0:
                body = self.rfile.read(content_length).decode("utf-8")

            # 소스 구분: cursor 또는 claude (기본값: claude)
            source_type = "CLAUDE"
            task_name = "작업"
            window_title = ""

            if body:
                try:
                    data = json.loads(body)
                    task_name = data.get("task", "작업")
                    window_title = data.get("title", "")
                    # source 파라미터로 Cursor/Claude 구분
                    req_source = data.get("source", "").lower()
                    if req_source == "cursor":
                        source_type = "CURSOR"
                    elif req_source == "claude":
                        source_type = "CLAUDE"
                except:
                    pass

            # 메시지 텍스트 생성 (소스 + 타이틀 표시)
            source_label = "CURSOR" if source_type == "CURSOR" else "CLAUDE"
            if window_title:
                # 타이틀이 너무 길면 잘라서 표시
                short_title = window_title[:40] + "..." if len(window_title) > 40 else window_title
                message = f"[{source_label}] {task_name} 완료\n{short_title}"
            else:
                message = f"[{source_label}] {task_name} 완료"

            # 중복 방지를 위한 dedup_key 생성
            dedup_key = f"{source_type.lower()}:done:{int(time.time())}"

            # 콜백 호출
            self.on_message(source_type, message, dedup_key)

            self._send_response(200, {"status": "ok", "message": "Notification sent", "source": source_type})
        except Exception as e:
            self._send_response(500, {"error": str(e)})

    def _handle_health(self):
        """헬스 체크"""
        self._send_response(200, {"status": "ok"})

    def _send_response(self, status_code: int, data: dict):
        """JSON 응답 전송"""
        response_body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def log_message(self, format, *args):
        """로그 메시지 억제 (너무 많이 찍히는 것 방지)"""
        pass


class ClaudeSource:
    """
    HTTP 서버 기반 클로드 알림 소스:
    - /claude_done 엔드포인트를 제공하여 클로드 hooks에서 호출 가능
    - 작업 완료 시 알림 전송
    """
    def __init__(
        self,
        on_message: Callable[[str, str, str], None],  # source, text, dedup_key
        port: int = 5001,
        on_status_change: Optional[Callable[[str, Optional[str]], None]] = None,  # status, error
    ):
        self.port = port
        self.on_message = on_message
        self.on_status_change = on_status_change

        self._server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()

    def start(self) -> None:
        """HTTP 서버 시작"""
        if self._thread and self._thread.is_alive():
            return

        self._stop_flag.clear()
        self._thread = threading.Thread(target=self._run, name="ClaudeSource", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """HTTP 서버 중지"""
        self._stop_flag.set()
        if self._server:
            try:
                self._server.shutdown()
            except:
                pass
        self._server = None

    def _run(self) -> None:
        """HTTP 서버 실행"""
        try:
            # 핸들러 팩토리 함수
            def handler_factory(*args, **kwargs):
                return ClaudeRequestHandler(self.on_message, *args, **kwargs)

            self._server = HTTPServer(("127.0.0.1", self.port), handler_factory)
            
            if self.on_status_change:
                self.on_status_change("CONNECTED", None)

            # 서버 실행 (stop_flag가 설정될 때까지)
            while not self._stop_flag.is_set():
                self._server.timeout = 1.0
                self._server.handle_request()
        except OSError as e:
            # 포트가 이미 사용 중이거나 권한 문제
            if self.on_status_change:
                self.on_status_change("ERROR", f"포트 {self.port} 사용 불가: {e}")
        except Exception as e:
            if self.on_status_change:
                self.on_status_change("ERROR", str(e))
        finally:
            if self.on_status_change:
                self.on_status_change("DISABLED", None)
