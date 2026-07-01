from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class PomodoroMode(str, Enum):
    WORK = "work"
    BREAK = "break"


@dataclass
class PomodoroTimer:
    work_seconds: int = 25 * 60
    break_seconds: int = 5 * 60
    mode: PomodoroMode = PomodoroMode.WORK
    remaining_seconds: float | None = None
    running: bool = False

    def __post_init__(self) -> None:
        if self.remaining_seconds is None:
            self.remaining_seconds = float(self.work_seconds)

    def toggle(self) -> None:
        self.running = not self.running

    def pause(self) -> None:
        self.running = False

    def reset(self) -> None:
        self.running = False
        self.remaining_seconds = float(self._duration_for_mode(self.mode))

    def tick(self, delta_seconds: float) -> None:
        if not self.running:
            return

        self.remaining_seconds = max(0.0, self.remaining_seconds - delta_seconds)
        if self.remaining_seconds <= 0:
            self._switch_mode()

    def label(self) -> str:
        total = int(self.remaining_seconds + 0.999)
        minutes = total // 60
        seconds = total % 60
        prefix = "WORK" if self.mode is PomodoroMode.WORK else "REST"
        return f"{prefix} {minutes:02d}:{seconds:02d}"

    def _switch_mode(self) -> None:
        self.mode = (
            PomodoroMode.BREAK
            if self.mode is PomodoroMode.WORK
            else PomodoroMode.WORK
        )
        self.remaining_seconds = float(self._duration_for_mode(self.mode))

    def _duration_for_mode(self, mode: PomodoroMode) -> int:
        return self.work_seconds if mode is PomodoroMode.WORK else self.break_seconds
