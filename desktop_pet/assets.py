from __future__ import annotations

"""Asset manifest for the v0.2.0 single-image atlases."""

from dataclasses import dataclass
from pathlib import Path

from desktop_pet.settings import ASSET_DIR


PET_SPRITE_FILE = "pixel_guy.png"
TILES_ATLAS_FILE = "tiles.png"
TILE_SOURCE_SIZE = 32


@dataclass(frozen=True)
class TileAtlasEntry:
    """A source rectangle inside assets/tiles.png."""

    x: int
    y: int
    width: int = TILE_SOURCE_SIZE
    height: int = TILE_SOURCE_SIZE


TILE_RECTS: dict[str, TileAtlasEntry] = {
    "dirt": TileAtlasEntry(0, 0),
    "grass_edge": TileAtlasEntry(32, 0),
    "stone": TileAtlasEntry(64, 0),
    "stone_edge": TileAtlasEntry(96, 0),
    "desert": TileAtlasEntry(128, 0),
    "snow": TileAtlasEntry(160, 0),
    "snow_edge": TileAtlasEntry(192, 0),
    "grass_clump": TileAtlasEntry(0, 32),
    "flower": TileAtlasEntry(32, 32),
    "pebble": TileAtlasEntry(64, 32),
    "cactus_small": TileAtlasEntry(96, 32),
    "dry_grass": TileAtlasEntry(128, 32),
    "snow_pile": TileAtlasEntry(160, 32),
}


def ensure_required_assets(asset_dir: Path = ASSET_DIR) -> None:
    """Raise when the v0.2.0 required atlas files are missing."""
    missing = [path for path in required_asset_paths(asset_dir) if not path.exists()]
    if missing:
        names = ", ".join(str(path.relative_to(asset_dir)) for path in missing)
        raise FileNotFoundError(f"Missing required assets: {names}")


def required_asset_paths(asset_dir: Path = ASSET_DIR) -> tuple[Path, ...]:
    """Return only the single pet sheet and single scene tile atlas."""
    return (
        asset_dir / PET_SPRITE_FILE,
        asset_dir / TILES_ATLAS_FILE,
    )
