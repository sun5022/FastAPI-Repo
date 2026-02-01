# Notification/core/config.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List

from dotenv import load_dotenv


@dataclass
class SlackTokens:
    """Slack 토큰 (민감 정보, .env에서만 로드)"""
    app_token: str
    bot_token: str
    allowed_channel_ids: List[str]


@dataclass
class GmailTokens:
    """Gmail 인증 정보 (민감 정보, .env에서만 로드)"""
    credentials_path: str
    token_path: str
    poll_seconds: int
    label_ids: List[str]


@dataclass
class TargetConfig:
    cursor_process_names: List[str]


def _csv_env(key: str, default: str = "") -> List[str]:
    value = os.getenv(key, default)
    items = [v.strip() for v in value.split(",") if v.strip()]
    return items


def load_tokens() -> tuple[SlackTokens, GmailTokens, TargetConfig]:
    """.env에서 토큰만 로드 (민감 정보)"""
    load_dotenv()

    slack = SlackTokens(
        app_token=os.getenv("SLACK_APP_TOKEN", "").strip(),
        bot_token=os.getenv("SLACK_BOT_TOKEN", "").strip(),
        allowed_channel_ids=_csv_env("SLACK_ALLOWED_CHANNEL_IDS", ""),
    )

    gmail = GmailTokens(
        credentials_path=os.getenv("GMAIL_CREDENTIALS_PATH", "credentials.json").strip(),
        token_path=os.getenv("GMAIL_TOKEN_PATH", "token.json").strip(),
        poll_seconds=int(os.getenv("GMAIL_POLL_SECONDS", "45")),
        label_ids=_csv_env("GMAIL_LABEL_IDS", "INBOX,UNREAD"),
    )

    target = TargetConfig(
        cursor_process_names=_csv_env("TARGET_CURSOR_PROCESS_NAMES", "cursor.exe,Cursor.exe"),
    )

    return slack, gmail, target
