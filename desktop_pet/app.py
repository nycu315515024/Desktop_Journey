from __future__ import annotations

import sys

from PySide6.QtCore import QElapsedTimer
from PySide6.QtWidgets import QApplication

from desktop_pet.window import DesktopPetWindow


def run() -> int:
    app = QApplication(sys.argv)
    clock = QElapsedTimer()
    clock.start()
    app.setProperty("desktop_journey_clock", clock)
    window = DesktopPetWindow()
    window.show()
    return app.exec()
