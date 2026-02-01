# Notification/core/window_state.py
# -*- coding: utf-8 -*-
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import win32con
import win32gui
import win32process
import win32api


@dataclass
class WindowMatch:
    hwnd: int
    pid: int
    process_name: str
    title: str
    rect: Tuple[int, int, int, int]  # left, top, right, bottom


class WindowState:
    ACTIVE = "ACTIVE"
    VISIBLE_NOT_ACTIVE = "VISIBLE_NOT_ACTIVE"
    OCCLUDED = "OCCLUDED"
    NOT_FOUND = "NOT_FOUND"


def _get_process_name(pid: int) -> str:
    """
    psutil 없이 pywin32만으로 간단히 처리:
    - OpenProcess + GetModuleFileNameEx는 환경에 따라 권한 문제 발생 가능.
    - 여기서는 win32process.GetModuleFileNameEx 사용 시도.
    """
    try:
        handle = win32api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_VM_READ, False, pid)
        try:
            path = win32process.GetModuleFileNameEx(handle, 0)
        finally:
            win32api.CloseHandle(handle)
        if not path:
            return ""
        name = path.split("\\")[-1]
        return name
    except Exception:
        return ""


def _enum_windows() -> List[int]:
    hwnds: List[int] = []

    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
            hwnds.append(hwnd)

    win32gui.EnumWindows(callback, None)
    return hwnds


def find_windows_by_process_names(process_names: List[str]) -> List[WindowMatch]:
    process_names_lower = {p.strip().lower() for p in process_names if p.strip()}
    results: List[WindowMatch] = []

    for hwnd in _enum_windows():
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc_name = _get_process_name(pid).strip()
            title = win32gui.GetWindowText(hwnd).strip()
            if not proc_name:
                continue

            if proc_name.lower() in process_names_lower:
                rect = win32gui.GetWindowRect(hwnd)
                results.append(WindowMatch(hwnd=hwnd, pid=pid, process_name=proc_name, title=title, rect=rect))
        except Exception:
            continue

    return results


def _get_root_hwnd(hwnd: int) -> int:
    try:
        return win32gui.GetAncestor(hwnd, win32con.GA_ROOT)
    except Exception:
        return hwnd


def _window_from_point(x: int, y: int) -> int:
    try:
        return win32gui.WindowFromPoint((x, y))
    except Exception:
        return 0


def _center_of_rect(rect: Tuple[int, int, int, int]) -> Tuple[int, int]:
    left, top, right, bottom = rect
    return (left + right) // 2, (top + bottom) // 2


def get_window_state_for_process(process_names: List[str]) -> str:
    """
    요구사항에 맞춘 상태 분류:

    1) ACTIVE: Cursor 창이 Foreground(활성 창)
    2) VISIBLE_NOT_ACTIVE: Foreground는 아니지만, Cursor 창 rect 중심점에서 최상단 창이 Cursor(= 가려지지 않음)
    3) OCCLUDED: Foreground도 아니고, 중심점 최상단 창이 Cursor가 아님(= 다른 창이 덮음)
    4) NOT_FOUND: 대상 창을 못 찾음
    """
    matches = find_windows_by_process_names(process_names)
    if not matches:
        return WindowState.NOT_FOUND

    # 여러 창이 있을 수 있어 우선 "가장 큰 면적" 창을 기준으로 잡음
    def area(m: WindowMatch) -> int:
        l, t, r, b = m.rect
        return max(0, r - l) * max(0, b - t)

    target = sorted(matches, key=area, reverse=True)[0]
    target_root = _get_root_hwnd(target.hwnd)

    fg = win32gui.GetForegroundWindow()
    fg_root = _get_root_hwnd(fg)

    if fg_root == target_root:
        return WindowState.ACTIVE

    cx, cy = _center_of_rect(target.rect)
    top_hwnd = _window_from_point(cx, cy)
    top_root = _get_root_hwnd(top_hwnd)

    if top_root == target_root:
        return WindowState.VISIBLE_NOT_ACTIVE

    return WindowState.OCCLUDED


def bring_process_windows_to_front(process_names: List[str]) -> bool:
    """
    지정한 프로세스 이름에 해당하는 창 중 가장 큰(메인) 창을 앞으로 띄운다.
    클로드 알림 클릭 시 Cursor 창을 활성화할 때 사용.
    """
    matches = find_windows_by_process_names(process_names)
    if not matches:
        return False
    def area(m: WindowMatch) -> int:
        l, t, r, b = m.rect
        return max(0, r - l) * max(0, b - t)
    target = sorted(matches, key=area, reverse=True)[0]
    root = _get_root_hwnd(target.hwnd)
    try:
        win32gui.ShowWindow(root, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(root)
        return True
    except Exception:
        return False
