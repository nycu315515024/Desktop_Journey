from __future__ import annotations

"""Windows taskbar(工作列) 位置偵測與 fallback。"""

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    """簡化版矩形資料，對應 Windows API 回傳的 taskbar 範圍。"""

    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


@dataclass(frozen=True)
class TaskbarInfo:
    """視窗定位時需要的 taskbar 位置與支援狀態。"""

    rect: Rect
    edge: str
    supported: bool


class APPBARDATA(ctypes.Structure):
    """Shell_NotifyIcon/AppBar API 使用的 Windows 結構。"""

    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uCallbackMessage", wintypes.UINT),
        ("uEdge", wintypes.UINT),
        ("rc", wintypes.RECT),
        ("lParam", wintypes.LPARAM),
    ]


ABE_LEFT = 0
ABE_TOP = 1
ABE_RIGHT = 2
ABE_BOTTOM = 3
ABM_GETTASKBARPOS = 5

EDGE_NAMES = {
    ABE_LEFT: "left",
    ABE_TOP: "top",
    ABE_RIGHT: "right",
    ABE_BOTTOM: "bottom",
}


def get_taskbar_info(screen_width: int, screen_height: int) -> TaskbarInfo:
    """讀取 Windows taskbar 位置；非 Windows 時使用底部 fallback。"""
    if sys.platform != "win32" or not hasattr(ctypes, "windll"):
        return fallback_taskbar_info(screen_width, screen_height)

    # v0.1.0 只完整支援底部工作列；其他方向會回報 unsupported 供視窗端 fallback。
    data = APPBARDATA()
    data.cbSize = ctypes.sizeof(APPBARDATA)
    result = ctypes.windll.shell32.SHAppBarMessage(ABM_GETTASKBARPOS, ctypes.byref(data))
    if result == 0:
        return fallback_taskbar_info(screen_width, screen_height)

    rect = Rect(data.rc.left, data.rc.top, data.rc.right, data.rc.bottom)
    edge = EDGE_NAMES.get(data.uEdge, "bottom")
    return TaskbarInfo(rect=rect, edge=edge, supported=edge == "bottom")


def fallback_taskbar_info(screen_width: int, screen_height: int) -> TaskbarInfo:
    """無法呼叫 Windows API 時，假設 taskbar 在螢幕底部。"""
    taskbar_height = 48
    return TaskbarInfo(
        rect=Rect(0, screen_height - taskbar_height, screen_width, screen_height),
        edge="bottom",
        supported=True,
    )
