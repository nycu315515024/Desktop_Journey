"""集中放置 v0.1.0 原型使用的固定設定值。"""

from pathlib import Path


# 視窗與顯示尺寸設定。
APP_NAME = "Desktop Journey"
OVERLAY_HEIGHT = 160

# 角色動畫設定；v0.1.0 角色固定原地走路，因此速度為 0。
PET_FRAME_SIZE = 64
PET_DISPLAY_SIZE = round(PET_FRAME_SIZE * 2 / 3)
PET_SPEED_PX_PER_SEC = 0.0
PET_ANIMATION_FPS = 10.0

# 場景切換暫時維持 5 秒，方便快速觀察原型效果。
SCENE_DURATION_SEC = 5
ASSET_DIR = Path(__file__).resolve().parent.parent / "assets"
