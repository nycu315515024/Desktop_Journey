from __future__ import annotations

"""桌面寵物 overlay 視窗、場景繪製與番茄鐘面板。"""

import ctypes
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    # 支援直接執行本檔或工具載入本檔時，仍能找到 desktop_pet package。
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from desktop_pet.assets import PET_SPRITE_FILE, TILE_RECTS, TILES_ATLAS_FILE, ensure_required_assets
from desktop_pet.pet import PetState
from desktop_pet.pomodoro import PomodoroTimer
from desktop_pet.scenes import SCENES_BY_KEY, STRIP_TEMPLATES_BY_ID, Scene, SceneCycle
from desktop_pet.settings import (
    APP_NAME,
    ASSET_DIR,
    OVERLAY_HEIGHT,
    PET_ANIMATION_FPS,
    PET_FRAME_SIZE,
    PET_SPEED_PX_PER_SEC,
    SCENE_DURATION_SEC,
)
from desktop_pet.taskbar import get_taskbar_info
from desktop_pet.weather import WeatherParticles


GROUND_TILE_LAYERS = 2
TILE_DRAW_SIZE = 8
DECOR_DRAW_HEIGHT = GROUND_TILE_LAYERS * TILE_DRAW_SIZE
SCENE_SCROLL_PX_PER_SEC = 24
SKY_TRANSPARENT_STOP = 0.2
SKY_OPACITY_SCALE = 0.6
SKY_MAX_ALPHA = int(100 * SKY_OPACITY_SCALE)
GWL_EXSTYLE = -20
HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
POMODORO_PANEL_WIDTH = 184
POMODORO_PANEL_HEIGHT = 58
POMODORO_PANEL_MARGIN = 12
TOPMOST_REASSERT_INTERVAL_MS = 250


def strip_decor_layout(
    template_id: str,
    strip_width_px: int,
) -> tuple[tuple[str, int], ...]:
    """Return fixed decor tile ids and local x offsets for one strip template."""
    template = STRIP_TEMPLATES_BY_ID.get(template_id)
    if template is None or strip_width_px <= 0:
        return ()

    max_x = max(0, strip_width_px - DECOR_DRAW_HEIGHT)
    return tuple(
        (placement.tile_id, min(placement.local_x, max_x))
        for placement in template.placements
    )


class PomodoroPanel(QWidget):
    """獨立可點擊的番茄鐘小視窗。"""

    def __init__(self, pomodoro: PomodoroTimer, scene_cycle: SceneCycle) -> None:
        """建立番茄鐘面板，並引用主視窗共用的計時與場景狀態。"""
        super().__init__()
        self.pomodoro = pomodoro
        self.scene_cycle = scene_cycle
        self.setWindowTitle("Desktop Journey Pomodoro")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFixedSize(POMODORO_PANEL_WIDTH, POMODORO_PANEL_HEIGHT)
        self.pomodoro_button_rect = QRect(13, 32, 74, 17)
        self.reset_button_rect = QRect(97, 32, 74, 17)

    def paintEvent(self, event) -> None:  # noqa: N802
        """用目前場景色彩畫出像素告示牌風格的番茄鐘。"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        scene_color = QColor(self.scene_cycle.scene.pomodoro_color)
        panel = QRect(0, 0, self.width(), self.height())
        painter.fillRect(panel, QColor("#00000000"))

        post_color = QColor("#6b4a2c")
        painter.fillRect(18, 41, 6, 17, post_color)
        painter.fillRect(self.width() - 24, 41, 6, 17, post_color)

        sign_rect = QRect(5, 3, self.width() - 10, 41)
        shadow_rect = sign_rect.translated(2, 2)
        painter.fillRect(shadow_rect, QColor(42, 33, 24, 130))
        painter.fillRect(sign_rect, scene_color.lighter(115))
        painter.fillRect(sign_rect.x(), sign_rect.y(), sign_rect.width(), 2, scene_color.lighter(150))
        painter.fillRect(sign_rect.x(), sign_rect.bottom() - 1, sign_rect.width(), 2, scene_color.darker(135))

        painter.setPen(QColor("#ffffff"))
        font = QFont("Consolas", 11)
        font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(font)
        painter.drawText(sign_rect.adjusted(8, 3, -8, -18), Qt.AlignmentFlag.AlignLeft, self.pomodoro.label())

        button_text = "PAUSE" if self.pomodoro.running else "START"
        self._draw_button(painter, self.pomodoro_button_rect, button_text, scene_color)
        self._draw_button(painter, self.reset_button_rect, "RESET", QColor("#666666"))
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        """只處理 START/PAUSE 與 RESET 按鈕區域。"""
        pos = event.position().toPoint()
        if self.pomodoro_button_rect.contains(pos):
            self.pomodoro.toggle()
            self.update()
        elif self.reset_button_rect.contains(pos):
            self.pomodoro.reset()
            self.update()
        else:
            event.ignore()

    def _draw_button(
        self,
        painter: QPainter,
        rect: QRect,
        text: str,
        color: QColor,
    ) -> None:
        """畫一個簡單像素按鈕。"""
        painter.fillRect(rect, color)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


class DesktopPetWindow(QWidget):
    """主 overlay 視窗，負責背景、天氣、地面與角色繪製。"""

    def __init__(self) -> None:
        """建立透明置頂視窗，初始化場景、天氣、角色與番茄鐘面板。"""
        super().__init__()
        ensure_required_assets()
        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.scene_cycle = SceneCycle(SCENE_DURATION_SEC)
        self.pomodoro = PomodoroTimer()
        self.pet = PetState(
            x=24,
            y=self._ground_top() - PET_FRAME_SIZE,
            width=PET_FRAME_SIZE,
            height=PET_FRAME_SIZE,
            speed_px_per_sec=PET_SPEED_PX_PER_SEC,
            animation_fps=PET_ANIMATION_FPS,
        )
        self.weather = WeatherParticles(800, OVERLAY_HEIGHT)
        self.weather.set_weather(self.scene_cycle.weather)
        self.pet_sheet = QPixmap(str(ASSET_DIR / PET_SPRITE_FILE))
        if not self.pet_sheet.isNull():
            self.pet.frame_count = max(1, self.pet_sheet.width() // PET_FRAME_SIZE)
        self.scene_tiles: dict[str, QPixmap] = {}
        self.scaled_scene_tiles: dict[str, QPixmap] = {}
        self.scaled_decor_tiles: dict[str, QPixmap] = {}
        self._load_scene_tiles()

        self._last_tick_ms: int | None = None

        self._position_above_taskbar()
        self._enable_click_through()
        self.pomodoro_panel = PomodoroPanel(self.pomodoro, self.scene_cycle)
        self._position_pomodoro_panel()
        self.pomodoro_panel.show()
        self._force_topmost()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(16)
        self.topmost_timer = QTimer(self)
        self.topmost_timer.timeout.connect(self._force_topmost)
        self.topmost_timer.start(TOPMOST_REASSERT_INTERVAL_MS)

    def _load_scene_tiles(self) -> None:
        """只載入 SCENES 實際引用的 tile，保持素材 cache 精簡。"""
        atlas = QPixmap(str(ASSET_DIR / TILES_ATLAS_FILE))
        if atlas.isNull():
            return

        for tile_id, rect in TILE_RECTS.items():
            self.scene_tiles[tile_id] = atlas.copy(rect.x, rect.y, rect.width, rect.height)

    def _position_above_taskbar(self) -> None:
        """依主要螢幕與 taskbar 位置放置 overlay。"""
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
        self._ensure_stream_strip_count(width)
        self.pet.y = self._ground_top() - self.pet.height
        self.weather.set_bounds(width, OVERLAY_HEIGHT)
        if hasattr(self, "pomodoro_panel"):
            self._position_pomodoro_panel()

    def _on_tick(self) -> None:
        """每個 timer tick 更新所有會動的狀態。"""
        current_ms = self._monotonic_ms()
        if self._last_tick_ms is None:
            self._last_tick_ms = current_ms
            return

        delta = min(0.05, max(0.0, (current_ms - self._last_tick_ms) / 1000.0))
        self._last_tick_ms = current_ms

        scene_changed = self.scene_cycle.tick(delta)
        if scene_changed:
            self.weather.set_weather(self.scene_cycle.weather)
        self.scene_cycle.advance_stream(SCENE_SCROLL_PX_PER_SEC * delta)
        self.weather.tick(delta)
        self.pomodoro.tick(delta)
        self.pet.tick(delta, 0, max(0, self.width() - self.pet.width))
        self.update()
        self.pomodoro_panel.update()

    def _monotonic_ms(self) -> int:
        """取得 app 啟動後經過的毫秒數。"""
        return QApplication.instance().property("desktop_journey_clock").elapsed()

    def paintEvent(self, event) -> None:  # noqa: N802
        """依序繪製場景、天氣與角色。"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        self._draw_scene(painter)
        self._draw_weather(painter)
        self._draw_pet(painter)
        painter.end()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        """保留 Esc 關閉視窗，方便開發測試。"""
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def _enable_click_through(self) -> None:
        """在 Windows 上讓主 overlay 不攔截滑鼠事件。"""
        if sys.platform != "win32" or not hasattr(ctypes, "windll"):
            return

        # 主 overlay 必須完全穿透滑鼠，番茄鐘改用獨立小視窗保留互動。
        hwnd = int(self.winId())
        user32 = ctypes.windll.user32
        current_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            current_style | WS_EX_LAYERED | WS_EX_TRANSPARENT,
        )
        self._set_hwnd_topmost(hwnd)

    def _force_topmost(self) -> None:
        """Reassert Win32 topmost ordering after other windows become active."""
        if sys.platform != "win32" or not hasattr(ctypes, "windll"):
            return

        self._show_and_raise(self)
        self._set_hwnd_topmost(int(self.winId()))
        if hasattr(self, "pomodoro_panel"):
            self._show_and_raise(self.pomodoro_panel)
            self._set_hwnd_topmost(int(self.pomodoro_panel.winId()))

    def _show_and_raise(self, window: QWidget) -> None:
        """Keep a tool window visible without asking for focus."""
        if not window.isVisible():
            window.show()
        window.raise_()

    def _set_hwnd_topmost(self, hwnd: int) -> None:
        """Keep a window in the topmost z-order without taking focus."""
        ctypes.windll.user32.SetWindowPos(
            hwnd,
            HWND_TOPMOST,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )

    def _position_pomodoro_panel(self) -> None:
        """把番茄鐘小視窗放在地面帶右下方。"""
        top_left = self.frameGeometry().topLeft()
        x = top_left.x() + self.width() - POMODORO_PANEL_WIDTH - POMODORO_PANEL_MARGIN
        y = top_left.y() + self._ground_top() - POMODORO_PANEL_HEIGHT + 10
        self.pomodoro_panel.move(x, y)

    def closeEvent(self, event) -> None:  # noqa: N802
        """主視窗關閉時，同步關閉獨立番茄鐘面板。"""
        if hasattr(self, "pomodoro_panel"):
            self.pomodoro_panel.close()
        super().closeEvent(event)

    def _draw_scene(self, painter: QPainter) -> None:
        """繪製天空漸變與地面；過渡期間同時使用新舊場景。"""
        scene = self.scene_cycle.scene
        ground_top = self._ground_top()

        self._draw_sky(painter, scene, ground_top)
        self._draw_ground(painter, ground_top)

        painter.fillRect(0, self.height() - 1, self.width(), 1, QColor("#202020"))

    def _draw_sky(self, painter: QPainter, scene, ground_top: int) -> None:
        """依場景顏色畫出由透明到淡色的天空漸變。"""
        sky_color = self._sky_color(scene)
        gradient = QLinearGradient(0, 0, 0, ground_top)
        transparent_sky = QColor(sky_color)
        transparent_sky.setAlpha(0)
        opaque_sky = QColor(sky_color)
        opaque_sky.setAlpha(SKY_MAX_ALPHA)
        gradient.setColorAt(0.0, transparent_sky)
        gradient.setColorAt(SKY_TRANSPARENT_STOP, transparent_sky)
        gradient.setColorAt(1.0, opaque_sky)
        painter.fillRect(0, 0, self.width(), ground_top, gradient)

    def _sky_color(self, scene) -> QColor:
        """回傳指定場景使用的天空主色。"""
        sky_color = QColor("#bde9ff")
        if scene.key == "desert":
            sky_color = QColor("#ffdca4")
        elif scene.key == "rainforest":
            sky_color = QColor("#a6d8c1")
        elif scene.key == "snowfield":
            sky_color = QColor("#d9ecff")
        return sky_color

    def _draw_ground(self, painter: QPainter, ground_top: int) -> None:
        """以 camera_x 連續捲動地面 tile。"""
        painter.fillRect(0, ground_top, self.width(), self.height() - ground_top, QColor("#00000000"))
        # camera_x 持續累積；只有繪製 offset 取餘數，避免低速捲動被整數截斷。
        strip_width = self.scene_cycle.strip_width_px
        x = -self.scene_cycle.stream_offset_px
        for strip in self.scene_cycle.strips:
            scene = SCENES_BY_KEY[strip.scene_key]
            rect = QRectF(x, ground_top, strip_width, self.height() - ground_top)
            self._draw_ground_strip(painter, scene, strip.template_id, rect)
            x += strip_width
            if x >= self.width():
                break

    def _draw_ground_strip(self, painter: QPainter, scene: Scene, template_id: str, rect: QRectF) -> None:
        """用裁切區域讓新場景從右側滑入，避免整段地面瞬間替換。"""
        painter.save()
        painter.setClipRect(rect.adjusted(0, -DECOR_DRAW_HEIGHT, 0, 0))
        for layer in range(GROUND_TILE_LAYERS):
            tile_id = scene.surface_tile_id if layer == 0 else scene.fill_tile_id
            tile = self._scaled_scene_tile(tile_id)
            if tile is None:
                continue
            y = rect.y() + layer * TILE_DRAW_SIZE
            x = rect.x()
            while x < rect.right():
                painter.drawPixmap(QPointF(x, y), tile)
                x += TILE_DRAW_SIZE
        self._draw_decor_layer(painter, scene, template_id, rect)
        painter.restore()

    def _draw_decor_layer(self, painter: QPainter, scene: Scene, template_id: str, rect: QRectF) -> None:
        """Draw deterministic per-strip decor near the ground edge."""
        for tile_id, local_x in strip_decor_layout(template_id, int(rect.width())):
            if tile_id not in scene.decor_tile_ids:
                continue
            tile = self._scaled_decor_tile(tile_id)
            if tile is None:
                continue
            painter.drawPixmap(QPointF(rect.x() + local_x, rect.y() - tile.height()), tile)

    def _ensure_stream_strip_count(self, viewport_width: int) -> None:
        """Keep enough strips to cover the overlay width plus one incoming strip."""
        strip_width = max(1, self.scene_cycle.strip_width_px)
        needed = viewport_width // strip_width + 2
        while len(self.scene_cycle.strips) < needed:
            self.scene_cycle.strips.append(self.scene_cycle._new_strip(self.scene_cycle.scene.key))

    def _ground_top(self) -> int:
        """計算角色站立的地面上緣 y 座標。"""
        ground_height = TILE_DRAW_SIZE * GROUND_TILE_LAYERS
        height = self.height() if self.height() > ground_height else OVERLAY_HEIGHT
        return height - ground_height

    def _scaled_scene_tile(self, tile_id: str) -> QPixmap | None:
        """把 32x32 原始 tile 快取成 overlay 實際繪製尺寸。"""
        if tile_id in self.scaled_scene_tiles:
            return self.scaled_scene_tiles[tile_id]

        tile = self.scene_tiles.get(tile_id)
        if tile is None or tile.isNull():
            return None

        scaled = tile.scaled(
            TILE_DRAW_SIZE,
            TILE_DRAW_SIZE,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        self.scaled_scene_tiles[tile_id] = scaled
        return scaled

    def _scaled_decor_tile(self, tile_id: str) -> QPixmap | None:
        """Scale decor tiles separately from ground tiles."""
        if tile_id in self.scaled_decor_tiles:
            return self.scaled_decor_tiles[tile_id]

        tile = self.scene_tiles.get(tile_id)
        if tile is None or tile.isNull():
            return None

        tile = self._crop_transparent_padding(tile)
        scaled = tile.scaledToHeight(
            DECOR_DRAW_HEIGHT,
            Qt.TransformationMode.FastTransformation,
        )
        self.scaled_decor_tiles[tile_id] = scaled
        return scaled

    def _crop_transparent_padding(self, tile: QPixmap) -> QPixmap:
        """Crop transparent padding so decor props fill their intended height."""
        image = tile.toImage()
        min_x = image.width()
        min_y = image.height()
        max_x = -1
        max_y = -1
        for y in range(image.height()):
            for x in range(image.width()):
                if image.pixelColor(x, y).alpha() == 0:
                    continue
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)

        if max_x < min_x or max_y < min_y:
            return tile
        return tile.copy(min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)

    def _draw_weather(self, painter: QPainter) -> None:
        """依目前天氣繪製太陽、雨或雪。"""
        if self.scene_cycle.weather == "sunny":
            painter.fillRect(self.width() - 76, 10, 18, 18, QColor("#ffd84d"))
            return

        ground_top = self._ground_top()
        if self.scene_cycle.weather == "rain":
            for particle in self.weather.particles:
                color = QColor("#4f8ed8")
                color.setAlpha(self._gradient_alpha(particle.y, ground_top, 220))
                painter.setPen(color)
                painter.drawLine(
                    int(particle.x),
                    int(particle.y),
                    int(particle.x - 5),
                    int(particle.y + particle.length),
                )
        elif self.scene_cycle.weather == "snow":
            for particle in self.weather.particles:
                color = QColor("#ffffff")
                color.setAlpha(self._gradient_alpha(particle.y, ground_top, 230))
                painter.setPen(color)
                painter.drawPoint(int(particle.x), int(particle.y))
                painter.drawPoint(int(particle.x + 1), int(particle.y))

    def _gradient_alpha(self, y: float, height: int, max_alpha: int) -> int:
        """讓天氣粒子透明度跟天空漸變一致。"""
        if height <= 0:
            return max_alpha

        transparent_until = height * SKY_TRANSPARENT_STOP
        if y <= transparent_until:
            return 0

        gradient_height = max(1.0, height - transparent_until)
        ratio = min(1.0, max(0.0, (y - transparent_until) / gradient_height))
        return int(max_alpha * ratio)

    def _draw_pet(self, painter: QPainter) -> None:
        """依目前角色影格繪製像素人物。"""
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
