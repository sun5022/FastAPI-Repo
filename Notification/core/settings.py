# Notification/core/settings.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class UiSettings:
    center_duration_ms: int = 3000
    toast_width: int = 420
    toast_height: int = 120
    toast_margin: int = 18
    font_point_size: int = 12


@dataclass
class PolicySettings:
    policy_active: str = "NONE"  # NONE / TOAST_ONLY / NORMAL
    policy_visible_not_active: str = "TOAST_ONLY"
    policy_occluded: str = "NORMAL"


@dataclass
class SourceEnableSettings:
    slack: bool = False
    gmail: bool = False
    claude: bool = True  # Claude 알림 활성화 여부 (기본값 True)
    cursor_suppression: bool = True  # Cursor 억제 로직 활성화 여부


@dataclass
class AppSettings:
    log_level: str = "INFO"
    ui: UiSettings = None
    policy: PolicySettings = None
    enable: SourceEnableSettings = None

    def __post_init__(self):
        if self.ui is None:
            self.ui = UiSettings()
        if self.policy is None:
            self.policy = PolicySettings()
        if self.enable is None:
            self.enable = SourceEnableSettings()


SETTINGS_FILE = "settings.json"


def load_settings() -> AppSettings:
    """settings.json에서 설정 로드"""
    if not os.path.exists(SETTINGS_FILE):
        # 기본 설정으로 새 파일 생성
        default = AppSettings()
        save_settings(default)
        return default

    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        return AppSettings(
            log_level=data.get("log_level", "INFO"),
            ui=UiSettings(**data.get("ui", {})),
            policy=PolicySettings(**data.get("policy", {})),
            enable=SourceEnableSettings(**data.get("enable", {})),
        )
    except Exception:
        # 파일 읽기 실패 시 기본값 반환
        return AppSettings()


def save_settings(settings: AppSettings) -> None:
    """settings.json에 설정 저장"""
    try:
        data = {
            "log_level": settings.log_level,
            "ui": asdict(settings.ui),
            "policy": asdict(settings.policy),
            "enable": asdict(settings.enable),
        }
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"설정 저장 실패: {e}")
