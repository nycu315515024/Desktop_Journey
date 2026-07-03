from __future__ import annotations

"""從測試人物來源圖產生 v0.1.0 使用的 pet_walk.png。"""

from collections import deque
from pathlib import Path
import sys


ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from desktop_pet.settings import ASSET_DIR, PET_FRAME_SIZE


SOURCE = ASSET_DIR / "pixel_guy_001_strolling_in_place.png"
OUTPUT = ASSET_DIR / "pet_walk.png"
FRAME_SOURCE_INDICES: tuple[int, ...] | None = (0, 1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1)


def is_background(color: QColor) -> bool:
    """判斷來源圖中的青綠背景色。"""
    red = color.red()
    green = color.green()
    blue = color.blue()
    return red < 80 and green > 150 and blue > 130 and abs(green - blue) < 95


def foreground_bounds(image: QImage) -> list[QRect]:
    """找出來源圖中每個人物影格的外框。"""
    width = image.width()
    height = image.height()
    mask = bytearray(width * height)

    # 來源圖是青綠背景的多影格截圖，先用連通區塊找出每個人物影格。
    for y in range(height):
        row = y * width
        for x in range(width):
            if not is_background(image.pixelColor(x, y)):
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
        if count > 1_000 and rect.width() > 40 and rect.height() > 80:
            bounds.append(rect)

    return sorted(bounds, key=lambda rect: rect.x())


def transparent_crop(image: QImage, rect: QRect) -> QImage:
    """裁切單一影格，並把背景轉成透明。"""
    cropped = image.copy(rect).convertToFormat(QImage.Format.Format_ARGB32)
    for y in range(cropped.height()):
        for x in range(cropped.width()):
            color = cropped.pixelColor(x, y)
            if is_background(color):
                color.setAlpha(0)
                cropped.setPixelColor(x, y, color)
    return cropped


def fit_into_frame(source: QImage) -> QImage:
    """把裁切出的角色縮放並置底到固定 64x64 影格。"""
    frame = QImage(PET_FRAME_SIZE, PET_FRAME_SIZE, QImage.Format.Format_ARGB32)
    frame.fill(Qt.GlobalColor.transparent)

    max_width = PET_FRAME_SIZE - 8
    max_height = PET_FRAME_SIZE - 4
    scaled_size = QSize(source.width(), source.height())
    scaled_size.scale(max_width, max_height, Qt.AspectRatioMode.KeepAspectRatio)
    scaled = source.scaled(
        scaled_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )

    painter = QPainter(frame)
    x = (PET_FRAME_SIZE - scaled.width()) // 2
    y = PET_FRAME_SIZE - scaled.height()
    painter.drawImage(x, y, scaled)
    painter.end()
    return frame


def build_sprite_sheet(source_path: Path = SOURCE, output_path: Path = OUTPUT) -> None:
    """依指定影格序列輸出橫向排列的 sprite sheet。"""
    image = QImage(str(source_path))
    if image.isNull():
        raise RuntimeError(f"Cannot load source image: {source_path}")

    bounds = foreground_bounds(image)
    if FRAME_SOURCE_INDICES is not None and len(bounds) > max(FRAME_SOURCE_INDICES):
        bounds = [bounds[index] for index in FRAME_SOURCE_INDICES]

    frames = []
    for rect in bounds:
        cropped = transparent_crop(image, rect)
        frames.append(fit_into_frame(cropped))
    if not frames:
        raise RuntimeError(f"No character frames found in: {source_path}")

    sheet = QImage(PET_FRAME_SIZE * len(frames), PET_FRAME_SIZE, QImage.Format.Format_ARGB32)
    sheet.fill(Qt.GlobalColor.transparent)
    painter = QPainter(sheet)
    for index, frame in enumerate(frames):
        painter.drawImage(index * PET_FRAME_SIZE, 0, frame)
    painter.end()

    if not sheet.save(str(output_path)):
        raise RuntimeError(f"Cannot save sprite sheet: {output_path}")
    print(f"Saved {len(frames)} frames to {output_path}")


if __name__ == "__main__":
    build_sprite_sheet()
