from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from desktop_pet.settings import ASSET_DIR, PET_FRAME_SIZE


def ensure_placeholder_assets(asset_dir: Path = ASSET_DIR) -> None:
    asset_dir.mkdir(parents=True, exist_ok=True)
    _create_pet_sheet(asset_dir / "pet_walk.png")
    _create_scene_tile(asset_dir / "grassland.png", "#72b85a", "#4d8f3d", "#d5f0ff")
    _create_scene_tile(asset_dir / "desert.png", "#d7a34a", "#b7792b", "#ffe0a3")
    _create_scene_tile(asset_dir / "rainforest.png", "#286b4f", "#1d4e3b", "#7cc28e")
    _create_scene_tile(asset_dir / "snowfield.png", "#dfeffc", "#aac9df", "#ffffff")


def _create_pet_sheet(path: Path) -> None:
    if path.exists():
        return

    frame_size = PET_FRAME_SIZE
    image = QImage(frame_size * 4, frame_size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

    for frame in range(4):
        x = frame * frame_size
        step = -2 if frame in (1, 3) else 2
        _draw_pet_frame(painter, x, 0, step)

    painter.end()
    image.save(str(path))


def _draw_pet_frame(painter: QPainter, ox: int, oy: int, step: int) -> None:
    skin = QColor("#e4b48b")
    hair = QColor("#3b2b2b")
    shirt = QColor("#3866d6")
    pants = QColor("#2d3648")
    boot = QColor("#1d1d24")

    painter.fillRect(ox + 28, oy + 9, 12, 12, skin)
    painter.fillRect(ox + 25, oy + 7, 12, 6, hair)
    painter.fillRect(ox + 39, oy + 14, 3, 3, QColor("#1a1a1a"))
    painter.fillRect(ox + 25, oy + 23, 17, 20, shirt)
    painter.fillRect(ox + 39, oy + 26, 9, 5, skin)
    painter.fillRect(ox + 28, oy + 43, 6, 13 + step, pants)
    painter.fillRect(ox + 38, oy + 43, 6, 13 - step, pants)
    painter.fillRect(ox + 25, oy + 56 + step, 11, 4, boot)
    painter.fillRect(ox + 36, oy + 56 - step, 11, 4, boot)


def _create_scene_tile(path: Path, base: str, dark: str, light: str) -> None:
    if path.exists():
        return

    image = QImage(32, 32, QImage.Format.Format_ARGB32)
    image.fill(QColor(base))
    painter = QPainter(image)
    painter.setPen(QPen(QColor(dark), 1))
    for x in range(0, 32, 6):
        painter.drawLine(x, 25, x + 3, 31)
    painter.setPen(QPen(QColor(light), 1))
    for x in range(2, 32, 9):
        painter.drawPoint(x, 20)
        painter.drawPoint(x + 1, 21)
    painter.end()
    image.save(str(path))
