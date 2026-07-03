from __future__ import annotations

"""Pomodoro(番茄鐘) 的純計時狀態，不包含任何 UI 繪製。"""

from dataclasses import dataclass
from enum import Enum


class PomodoroMode(str, Enum):
    """番茄鐘目前處於工作或休息模式。"""

    WORK = "work"
    BREAK = "break"


@dataclass
class PomodoroTimer:
    """處理番茄鐘開始、暫停、重設與工作/休息切換。"""

    work_seconds: int = 25 * 60
    break_seconds: int = 5 * 60
    mode: PomodoroMode = PomodoroMode.WORK
    remaining_seconds: float | None = None
    running: bool = False

    def __post_init__(self) -> None:
        """未指定剩餘秒數時，從工作時間開始倒數。"""
        if self.remaining_seconds is None:
            self.remaining_seconds = float(self.work_seconds)

    def toggle(self) -> None:
        """切換開始/暫停狀態。"""
        self.running = not self.running

    def reset(self) -> None:
        """重設目前模式的倒數，並停止計時。"""
        self.running = False
        self.remaining_seconds = float(self._duration_for_mode(self.mode))

    def tick(self, delta_seconds: float) -> None:
        """依經過秒數推進倒數，歸零後切換模式。"""
        if not self.running:
            return

        self.remaining_seconds = max(0.0, self.remaining_seconds - delta_seconds)
        if self.remaining_seconds <= 0:
            self._switch_mode()

    def label(self) -> str:
        """回傳 UI 顯示用的模式與 mm:ss 字串。"""
        total = int(self.remaining_seconds + 0.999)
        minutes = total // 60
        seconds = total % 60
        prefix = "WORK" if self.mode is PomodoroMode.WORK else "REST"
        return f"{prefix} {minutes:02d}:{seconds:02d}"

    def _switch_mode(self) -> None:
        """工作與休息模式互切，並載入新模式的完整秒數。"""
        self.mode = (
            PomodoroMode.BREAK
            if self.mode is PomodoroMode.WORK
            else PomodoroMode.WORK
        )
        self.remaining_seconds = float(self._duration_for_mode(self.mode))

    def _duration_for_mode(self, mode: PomodoroMode) -> int:
        """取得指定模式的總秒數。"""
        return self.work_seconds if mode is PomodoroMode.WORK else self.break_seconds
