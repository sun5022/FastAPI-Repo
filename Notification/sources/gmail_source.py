# Notification/sources/gmail_source.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import threading
import time
from typing import Callable, List, Optional, Set, Tuple

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


class GmailSource:
    """
    Gmail API 폴링:
    - labelIds(INBOX, UNREAD 등) 기준으로 unread 메시지를 조회
    - 신규 message id를 감지하면 콜백으로 전달
    """
    def __init__(
        self,
        credentials_path: str,
        token_path: str,
        poll_seconds: int,
        label_ids: List[str],
        on_message: Callable[[str, str, str], None],  # source, text, dedup_key
        on_status_change: Optional[Callable[[str, Optional[str]], None]] = None,  # status, error
    ):
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.poll_seconds = max(15, poll_seconds)
        self.label_ids = [l.strip() for l in label_ids if l.strip()]
        self.on_message = on_message
        self.on_status_change = on_status_change

        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()
        self._seen_ids: Set[str] = set()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="GmailSource", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_flag.set()

    def _get_service(self):
        creds: Optional[Credentials] = None

        if os.path.exists(self.token_path):
            creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(self.credentials_path):
                    raise FileNotFoundError(f"Gmail credentials json not found: {self.credentials_path}")
                flow = InstalledAppFlow.from_client_secrets_file(self.credentials_path, SCOPES)
                creds = flow.run_local_server(port=0)
            with open(self.token_path, "w", encoding="utf-8") as f:
                f.write(creds.to_json())

        return build("gmail", "v1", credentials=creds)

    def _fetch_unread(self, service) -> List[str]:
        resp = (
            service.users()
            .messages()
            .list(userId="me", labelIds=self.label_ids, maxResults=5)
            .execute()
        )
        messages = resp.get("messages", []) or []
        return [m.get("id") for m in messages if m.get("id")]

    def _fetch_headers(self, service, msg_id: str) -> Tuple[str, str]:
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=msg_id, format="metadata", metadataHeaders=["From", "Subject"])
            .execute()
        )
        headers = msg.get("payload", {}).get("headers", []) or []
        header_map = {h.get("name", ""): h.get("value", "") for h in headers}
        from_value = (header_map.get("From") or "").strip()
        subject_value = (header_map.get("Subject") or "").strip()
        return from_value, subject_value

    def _run(self) -> None:
        try:
            service = self._get_service()
            if self.on_status_change:
                self.on_status_change("OK", None)
        except Exception as e:
            # 인증 실패/파일 없음 등은 조용히 종료(메인에서 로그로 안내하는 방향이 좋음)
            if self.on_status_change:
                self.on_status_change("ERROR", str(e))
            return

        while not self._stop_flag.is_set():
            try:
                ids = self._fetch_unread(service)
                new_ids = [mid for mid in ids if mid not in self._seen_ids]
                for mid in new_ids:
                    self._seen_ids.add(mid)
                    from_value, subject_value = self._fetch_headers(service, mid)

                    short_from = from_value
                    short_subject = subject_value
                    if len(short_from) > 80:
                        short_from = short_from[:80] + "…"
                    if len(short_subject) > 140:
                        short_subject = short_subject[:140] + "…"

                    msg = f"[GMAIL] {short_from} : {short_subject}"
                    dedup_key = f"gmail:{mid}"
                    self.on_message("GMAIL", msg, dedup_key)

                # 성공적으로 폴링 완료
                if self.on_status_change:
                    self.on_status_change("OK", None)
            except Exception as e:
                # 네트워크/일시 오류는 다음 폴링에서 재시도
                if self.on_status_change:
                    self.on_status_change("ERROR", str(e))
                pass

            time.sleep(self.poll_seconds)
