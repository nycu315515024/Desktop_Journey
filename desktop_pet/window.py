from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from desktop_pet.assets import ensure_placeholder_assets
from desktop_pet.pet import PetState
from desktop_pet.pomodoro import PomodoroTimer
from desktop_pet.scenes import SceneCycle
from desktop_pet.settings import (
    ASSET_DIR,
    OVERLAY_HEIGHT,
    PET_ANIMATION_FPS,
    PET_FRAME_SIZE,
    PET_SPEED_PX_PER_SEC,
    SCENE_DURATION_SEC,
)
from desktop_pet.taskbar import get_taskbar_info
from desktop_pet.weather import WeatherParticles


class DesktopPetWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        ensure_placeholder_assets()
        self.setWindowTitle("Desktop Journey")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self.scene_cycle = SceneCycle(SCENE_DURATION_SEC)
        self.pomodoro = PomodoroTimer()
        self.pet = PetState(
            x=24,
            y=OVERLAY_HEIGHT - PET_FRAME_SIZE - 22,
            width=PET_FRAME_SIZE,
            height=PET_FRAME_SIZE,
            speed_px_per_sec=PET_SPEED_PX_PER_SEC,
            animation_fps=PET_ANIMATION_FPS,
        )
        self.weather = WeatherParticles(800, OVERLAY_HEIGHT)
        self.weather.set_weather(self.scene_cycle.weather)
        self.pet_sheet = QPixmap(str(ASSET_DIR / "pet_walk.png"))
        self.scene_tiles: dict[str, QPixmap] = {}
        self._load_scene_tiles()

        self.pomodoro_button_rect = QRect()
        self.reset_button_rect = QRect()
        self._last_tick_ms: int | None = None

        self._position_above_taskbar()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(16)

    def _load_scene_tiles(self) -> None:
        for path in Path(ASSET_DIR).glob("*.png"):
            if path.name != "pet_walk.png":
                self.scene_tiles[path.name] = QPixmap(str(path))

    def _position_above_taskbar(self) -> None:
        screen = QApplication.primaryScreen()
        geometry = screen.geometry()
        taskbar = get_taskbar_info(geometry.width(), geometry.height())
        width = geometry.width()
        x = geometry.left()

        if taskbar.supported:
            y = geometry.top() + max(0, taskbar.rect.top - OVERLAY_HEIGHT)
        else:
            y = geometry.bottom() - 47 - OVERLAY_HEIGHT

        self.setGeometry(x, y, width, OVERLAY_HEIGHT)
        self.weather.set_bounds(width, OVERLAY_HEIGHT)

    def _on_tick(self) -> None:
        now = self.timer.remainingTime()
        current_ms = self._monotonic_ms()
        if self._last_tick_ms is None:
            self._last_tick_ms = current_ms
            return

        delta = min(0.05, max(0.0, (current_ms - self._last_tick_ms) / 1000.0))
        self._last_tick_ms = current_ms

        scene_changed = self.scene_cycle.tick(delta)
        if scene_changed:
            self.weather.set_weather(self.scene_cycle.weather)
        self.weather.tick(delta)
        self.pomodoro.tick(delta)
        self.pet.tick(delta, 0, max(0, self.width() - self.pet.width))
        self.update()

    def _monotonic_ms(self) -> int:
        return QApplication.instance().property("desktop_journey_clock").elapsed()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        self._draw_scene(painter)
        self._draw_weather(painter)
        self._draw_pet(painter)
        self._draw_pomodoro(painter)
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        pos = event.position().toPoint()
        if self.pomodoro_button_rect.contains(pos):
            self.pomodoro.toggle()
            self.update()
        elif self.reset_button_rect.contains(pos):
            self.pomodoro.reset()
            self.update()
        else:
            event.ignore()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def _draw_scene(self, painter: QPainter) -> None:
        scene = self.scene_cycle.scene
        tile = self.scene_tiles.get(scene.tile_file)
        ground_top = self.height() - 42
        sky_color = QColor("#bde9ff")
        if scene.key == "desert":
            sky_color = QColor("#ffdca4")
        elif scene.key == "rainforest":
            sky_color = QColor("#a6d8c1")
        elif scene.key == "snowfield":
            sky_color = QColor("#d9ecff")

        painter.fillRect(0, ground_top - 34, self.width(), 34, sky_color)
        painter.fillRect(0, ground_top, self.width(), self.height() - ground_top, QColor("#00000000"))
        if tile and not tile.isNull():
            for x in range(0, self.width(), tile.width()):
                painter.drawPixmap(x, ground_top, tile)
        painter.fillRect(0, ground_top + 31, self.width(), 1, QColor("#202020"))

    def _draw_weather(self, painter: QPainter) -> None:
        if self.scene_cycle.weather == "sunny":
            painter.fillRect(self.width() - 76, 10, 18, 18, QColor("#ffd84d"))
            return

        if self.scene_cycle.weather == "rain":
            painter.setPen(QColor("#4f8ed8"))
            for particle in self.weather.particles:
                painter.drawLine(
                    int(particle.x),
                    int(particle.y),
                    int(particle.x - 5),
                    int(particle.y + particle.length),
                )
        elif self.scene_cycle.weather == "snow":
            painter.setPen(QColor("#ffffff"))
            for particle in self.weather.particles:
                painter.drawPoint(int(particle.x), int(particle.y))
                painter.drawPoint(int(particle.x + 1), int(particle.y))

    def _draw_pet(self, painter: QPainter) -> None:
        frame_rect = QRect(
            self.pet.frame_index * PET_FRAME_SIZE,
            0,
            PET_FRAME_SIZE,
            PET_FRAME_SIZE,
        )
        target = QRect(int(self.pet.x), int(self.pet.y), self.pet.width, self.pet.height)
        if self.pet.direction == -1:
            painter.save()
            painter.translate(target.center().x(), 0)
            painter.scale(-1, 1)
            flipped_target = QRect(
                -target.width() // 2,
                target.y(),
                target.width(),
                target.height(),
            )
            painter.drawPixmap(flipped_target, self.pet_sheet, frame_rect)
            painter.restore()
        else:
            painter.drawPixmap(target, self.pet_sheet, frame_rect)

    def _draw_pomodoro(self, painter: QPainter) -> None:
        panel_width = 184
        panel_height = 58
        margin = 12
        panel = QRect(
            self.width() - panel_width - margin,
            self.height() - panel_height - margin,
            panel_width,
            panel_height,
        )
        scene_color = QColor(self.scene_cycle.scene.pomodoro_color)
        painter.fillRect(panel, QColor(22, 24, 26, 225))
        painter.fillRect(panel.x(), panel.y(), 5, panel.height(), scene_color)

        painter.setPen(QColor("#f5f5f5"))
        font = QFont("Consolas", 11)
        font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(font)
        painter.drawText(panel.adjusted(12, 7, -8, -30), Qt.AlignmentFlag.AlignLeft, self.pomodoro.label())

        button_text = "PAUSE" if self.pomodoro.running else "START"
        self.pomodoro_button_rect = QRect(panel.x() + 12, panel.y() + 31, 76, 18)
        self.reset_button_rect = QRect(panel.x() + 96, panel.y() + 31, 76, 18)
        self._draw_button(painter, self.pomodoro_button_rect, button_text, scene_color)
        self._draw_button(painter, self.reset_button_rect, "RESET", QColor("#666666"))

    def _draw_button(
        self,
        painter: QPainter,
        rect: QRect,
        text: str,
        color: QColor,
    ) -> None:
        painter.fillRect(rect, color)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
