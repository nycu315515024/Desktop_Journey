from __future__ import annotations

"""Build pixel_guy.png from the hatch walking-right strip."""

from collections import deque
from pathlib import Path
import sys


ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from desktop_pet.assets import PET_SPRITE_FILE
from desktop_pet.settings import ASSET_DIR, PET_FRAME_SIZE


SOURCE = ROOT_DIR / "hatch_runs" / "pixel_guy_codex_pet_20260704" / "extra" / "walking-right.png"
OUTPUT = ASSET_DIR / PET_SPRITE_FILE
FRAME_COUNT = 25
SOURCE_FRAME_COUNT = 8
REFERENCE_TARGET_HEIGHT = 60
BACKGROUND_DISTANCE_THRESHOLD = 120
FRAME_SOURCE_INDICES = tuple(round(index * (SOURCE_FRAME_COUNT - 1) / 23) for index in range(24)) + (0,)


def color_distance(left: QColor, right: QColor) -> int:
    return (
        abs(left.red() - right.red())
        + abs(left.green() - right.green())
        + abs(left.blue() - right.blue())
    )


def is_background(color: QColor, background: QColor) -> bool:
    if color.alpha() == 0:
        return True
    return color_distance(color, background) <= BACKGROUND_DISTANCE_THRESHOLD


def foreground_bounds(image: QImage) -> list[QRect]:
    background = image.pixelColor(0, 0)
    width = image.width()
    height = image.height()
    mask = bytearray(width * height)

    for y in range(height):
        row = y * width
        for x in range(width):
            if not is_background(image.pixelColor(x, y), background):
                mask[row + x] = 1

    visited = bytearray(width * height)
    bounds: list[QRect] = []
    for start in range(width * height):
        if not mask[start] or visited[start]:
            continue

        queue = deque([start])
        visited[start] = 1
        min_x = max_x = start % width
        min_y = max_y = start // width
        count = 0

        while queue:
            current = queue.popleft()
            count += 1
            x = current % width
            y = current // width
            min_x = min(min_x, x)
            max_x = max(max_x, x)
            min_y = min(min_y, y)
            max_y = max(max_y, y)

            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if nx < 0 or ny < 0 or nx >= width or ny >= height:
                    continue
                index = ny * width + nx
                if mask[index] and not visited[index]:
                    visited[index] = 1
                    queue.append(index)

        rect = QRect(min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)
        if count > 10_000 and rect.width() > 80 and rect.height() > 120:
            bounds.append(rect)

    return sorted(bounds, key=lambda rect: rect.x())


def transparent_crop(image: QImage, rect: QRect) -> QImage:
    background = image.pixelColor(0, 0)
    cropped = image.copy(rect).convertToFormat(QImage.Format.Format_ARGB32)
    for y in range(cropped.height()):
        for x in range(cropped.width()):
            color = cropped.pixelColor(x, y)
            if is_background(color, background):
                color.setAlpha(0)
                color.setRed(0)
                color.setGreen(0)
                color.setBlue(0)
                cropped.setPixelColor(x, y, color)
    return cropped


def fit_into_frame(source: QImage) -> QImage:
    frame = QImage(PET_FRAME_SIZE, PET_FRAME_SIZE, QImage.Format.Format_ARGB32)
    frame.fill(Qt.GlobalColor.transparent)

    target_size = QSize(source.width(), source.height())
    target_size.scale(
        PET_FRAME_SIZE - 4,
        REFERENCE_TARGET_HEIGHT,
        Qt.AspectRatioMode.KeepAspectRatio,
    )
    scaled = source.scaled(
        target_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )

    painter = QPainter(frame)
    x = (PET_FRAME_SIZE - scaled.width()) // 2
    y = PET_FRAME_SIZE - scaled.height()
    painter.drawImage(x, y, scaled)
    painter.end()
    return frame


def source_frames(source_path: Path = SOURCE) -> list[QImage]:
    image = QImage(str(source_path))
    if image.isNull():
        raise RuntimeError(f"Cannot load source sprite sheet: {source_path}")

    bounds = foreground_bounds(image)
    if len(bounds) != SOURCE_FRAME_COUNT:
        raise RuntimeError(f"Expected {SOURCE_FRAME_COUNT} source poses, got {len(bounds)}")

    return [fit_into_frame(transparent_crop(image, rect)) for rect in bounds]


def build_sprite_sheet(source_path: Path = SOURCE, output_path: Path = OUTPUT) -> None:
    frames = source_frames(source_path)
    sheet = QImage(PET_FRAME_SIZE * FRAME_COUNT, PET_FRAME_SIZE, QImage.Format.Format_ARGB32)
    sheet.fill(Qt.GlobalColor.transparent)

    painter = QPainter(sheet)
    for frame_index, source_index in enumerate(FRAME_SOURCE_INDICES):
        painter.drawImage(frame_index * PET_FRAME_SIZE, 0, frames[source_index])
    painter.end()

    if not sheet.save(str(output_path)):
        raise RuntimeError(f"Cannot save sprite sheet: {output_path}")
    print(f"Saved {FRAME_COUNT} frames to {output_path}")


if __name__ == "__main__":
    build_sprite_sheet()
