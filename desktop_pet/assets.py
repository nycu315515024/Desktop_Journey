from __future__ import annotations

"""集中管理 v0.1.0 啟動時必要的素材檢查。"""

from pathlib import Path

from desktop_pet.scenes import SCENES
from desktop_pet.settings import ASSET_DIR


def ensure_required_assets(asset_dir: Path = ASSET_DIR) -> None:
    """確認執行時必要素材都存在，缺少時提早失敗。"""
    missing = [path for path in required_asset_paths(asset_dir) if not path.exists()]
    if missing:
        names = ", ".join(str(path.relative_to(asset_dir)) for path in missing)
        raise FileNotFoundError(f"Missing required assets: {names}")


def required_asset_paths(asset_dir: Path = ASSET_DIR) -> tuple[Path, ...]:
    """依目前場景設定推導 app 真正會載入的素材清單。"""
    tile_files = {
        scene.surface_tile_file
        for scene in SCENES
    } | {
        scene.fill_tile_file
        for scene in SCENES
    }

    # v0.1.0 只保留執行時會載入的角色圖與場景 tile，避免舊占位素材被重新產生。
    return (asset_dir / "pet_walk.png",) + tuple(
        asset_dir / tile_file for tile_file in sorted(tile_files)
    )
