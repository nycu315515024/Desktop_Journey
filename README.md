# Desktop Journey v0.1.0

Windows-only desktop pet(桌面寵物) prototype(原型)，使用 Python + PySide6 建立。

v0.1.0 的目標是先完成可驗證的桌面原型：透明置頂 overlay(覆蓋視窗)、像素角色原地走路、tile(方塊) 地面、場景捲動、簡易場景過渡、天氣粒子，以及 Pomodoro(番茄鐘) 小面板。

## Features

- 透明、無邊框、always-on-top(永遠置頂) overlay。
- overlay 會貼齊 Windows taskbar(工作列) 上方。
- 背景區域支援 click-through(點擊穿透)，降低對桌面操作的干擾。
- 角色固定在原地走路，不沿著工作列左右移動。
- 場景使用 camera_x(攝影機水平位置) 持續捲動，讓角色看起來像在前進。
- 場景切換時，新場景會從右側滑入。
- 支援 grassland(草原)、desert(沙漠)、rainforest(雨林)、snowfield(雪原)。
- 支援 sunny(晴天)、rain(下雨)、snow(下雪) 的簡易天氣效果。
- Pomodoro 可 start/pause/reset(開始/暫停/重設)，視覺以像素告示牌呈現。

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run

```powershell
python main.py
```

目前主要支援 Windows bottom taskbar(底部工作列)。其他 taskbar 位置仍屬於後續版本改善項目。

## Controls

- Click START/PAUSE to start or pause Pomodoro.
- Click RESET to reset the current Pomodoro session.
- Press `Esc` while the overlay is focused to quit.

## Assets

目前 runtime(執行時) 需要的主要素材：

- `assets/pet_walk.png`
- `assets/tiles/edge_grass_dirt_bottom.png`
- `assets/tiles/dirt.png`
- `assets/tiles/edge_dirt_stone_bottom.png`
- `assets/tiles/stone.png`

目前保留的 source asset(來源素材)：

- `assets/pixel_guy_001_strolling_in_place.png`

重新產生角色 sprite sheet(精靈圖表)：

```powershell
python scripts\build_pixel_guy_sprite.py
```

## Tests

```powershell
python -m unittest discover -s tests
python -m compileall desktop_pet main.py tests scripts
```

## Scope

v0.1.0 還不是正式 v1.0.0。這個版本先保留原型能力，不包含 installer(安裝檔)、system tray(系統托盤)、設定 UI、完整 world/chunk streaming(世界/區塊串流)，也尚未完成正式美術整理。
