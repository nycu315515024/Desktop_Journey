from __future__ import annotations

"""Build the v0.2.0 scene tile atlas at assets/tiles.png."""

from pathlib import Path
import sys


ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtGui import QColor, QImage, QPainter

from desktop_pet.assets import TILE_RECTS, TILES_ATLAS_FILE
from desktop_pet.settings import ASSET_DIR


TILE_COLORS = {
    "dirt": ("#8a5a32", "#6f4325"),
    "grass_edge": ("#4f9a48", "#7b5a32"),
    "stone": ("#7f8790", "#5f666e"),
    "stone_edge": ("#8a5a32", "#7f8790"),
    "desert": ("#edcdaf", "#a6907a"),
    "snow": ("#f0ecec", "#ecedf0"),
    "snow_edge": ("#f0ecec", "#ecedf0"),
}

TILE_ACCENTS = {
    "dirt": (
        (5, 20, "#9c6a3d"),
        (18, 25, "#5f351d"),
        (26, 18, "#a77545"),
    ),
    "grass_edge": (
        (4, 5, "#69b65d"),
        (13, 10, "#2f7d35"),
        (24, 6, "#89c96f"),
        (20, 20, "#9a6a3a"),
    ),
    "stone": (
        (6, 7, "#9aa1aa"),
        (16, 18, "#555c64"),
        (25, 10, "#b2b7bd"),
    ),
    "stone_edge": (
        (8, 7, "#a86c3d"),
        (20, 12, "#6f4325"),
        (7, 23, "#a2a8af"),
        (25, 26, "#5f666e"),
    ),
    "desert": (
        (5, 7, "#f6d9bf"),
        (15, 20, "#b9a18a"),
        (25, 26, "#8f7965"),
    ),
    "snow": (
        (6, 7, "#ffffff"),
        (16, 18, "#d7dbe2"),
        (25, 10, "#f7f4f4"),
    ),
    "snow_edge": (
        (6, 8, "#ffffff"),
        (18, 12, "#d7dbe2"),
        (8, 24, "#f7f4f4"),
        (25, 26, "#d4d8df"),
    ),
}


def build_tiles_atlas(output_path: Path = ASSET_DIR / TILES_ATLAS_FILE) -> None:
    atlas_width = max(entry.x + entry.width for entry in TILE_RECTS.values())
    atlas_height = max(entry.y + entry.height for entry in TILE_RECTS.values())
    atlas = QImage(atlas_width, atlas_height, QImage.Format.Format_ARGB32)
    atlas.fill(QColor("#00000000"))

    painter = QPainter(atlas)
    for tile_id, rect in TILE_RECTS.items():
        top_color, bottom_color = TILE_COLORS[tile_id]
        painter.fillRect(rect.x, rect.y, rect.width, rect.height, QColor(bottom_color))
        painter.fillRect(rect.x, rect.y, rect.width, rect.height // 2, QColor(top_color))
        painter.fillRect(rect.x, rect.y, rect.width, 2, QColor(top_color).lighter(125))
        painter.fillRect(rect.x, rect.y + rect.height - 2, rect.width, 2, QColor(bottom_color).darker(120))
        for x, y, color in TILE_ACCENTS[tile_id]:
            painter.fillRect(rect.x + x, rect.y + y, 2, 1, QColor(color))
    painter.end()

    if not atlas.save(str(output_path)):
        raise RuntimeError(f"Cannot save tile atlas: {output_path}")
    print(f"Saved tile atlas to {output_path}")


if __name__ == "__main__":
    build_tiles_atlas()
