from __future__ import annotations

"""建立 Qt 應用程式並啟動桌面寵物主視窗。"""

import sys

from PySide6.QtCore import QElapsedTimer
from PySide6.QtWidgets import QApplication

from desktop_pet.window import DesktopPetWindow


def run() -> int:
    """啟動 PySide6 event loop(事件迴圈)。"""
    app = QApplication(sys.argv)
    clock = QElapsedTimer()
    clock.start()
    # 共用單調遞增計時器，避免各元件自行用不同時間來源造成動畫不同步。
    app.setProperty("desktop_journey_clock", clock)
    window = DesktopPetWindow()
    window.show()
    return app.exec()
