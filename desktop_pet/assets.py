from __future__ import annotations

"""集中管理啟動時必要的素材檢查。"""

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
    """依目前場景設定推導 app 真正會載入的角色與場景 strip 素材。"""
    strip_files = {
        strip_file
        for scene in SCENES
        for strip_file in (scene.strip_file, scene.transition_strip_file)
        if strip_file is not None
    }
    decoration_files = {
        scene.decoration_file
        for scene in SCENES
    } | {
        scene.tree_file
        for scene in SCENES
    }
    return (asset_dir / "pet_walk.png",) + tuple(
        asset_dir / asset_file for asset_file in sorted(strip_files | decoration_files)
    )
