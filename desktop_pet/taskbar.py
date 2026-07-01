from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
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
    rect: Rect
    edge: str
    supported: bool


class APPBARDATA(ctypes.Structure):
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
    if sys.platform != "win32" or not hasattr(ctypes, "windll"):
        return fallback_taskbar_info(screen_width, screen_height)

    data = APPBARDATA()
    data.cbSize = ctypes.sizeof(APPBARDATA)
    result = ctypes.windll.shell32.SHAppBarMessage(ABM_GETTASKBARPOS, ctypes.byref(data))
    if result == 0:
        return fallback_taskbar_info(screen_width, screen_height)

    rect = Rect(data.rc.left, data.rc.top, data.rc.right, data.rc.bottom)
    edge = EDGE_NAMES.get(data.uEdge, "bottom")
    return TaskbarInfo(rect=rect, edge=edge, supported=edge == "bottom")


def fallback_taskbar_info(screen_width: int, screen_height: int) -> TaskbarInfo:
    taskbar_height = 48
    return TaskbarInfo(
        rect=Rect(0, screen_height - taskbar_height, screen_width, screen_height),
        edge="bottom",
        supported=True,
    )
