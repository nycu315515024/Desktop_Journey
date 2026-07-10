from __future__ import annotations

"""桌面寵物 overlay 視窗、場景繪製與番茄鐘面板。"""

import ctypes
from dataclasses import dataclass
import math
from pathlib import Path
import random
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    # 支援直接執行本檔或工具載入本檔時，仍能找到 desktop_pet package。
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtCore import QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from desktop_pet.assets import ensure_required_assets
from desktop_pet.pet import PetState
from desktop_pet.pomodoro import PomodoroTimer
from desktop_pet.scenes import SCENES, Scene, SceneCycle
from desktop_pet.settings import (
    APP_NAME,
    ASSET_DIR,
    OVERLAY_HEIGHT,
    PET_ANIMATION_FPS,
    PET_DISPLAY_SIZE,
    PET_FRAME_SIZE,
    PET_SPEED_PX_PER_SEC,
    SCENE_DURATION_SEC,
)
from desktop_pet.taskbar import get_taskbar_info
from desktop_pet.weather import WeatherParticles


GROUND_STRIP_HEIGHT = 32
DECORATION_FRAME_WIDTH = 64
DECORATION_GROUND_OVERLAP = 2
DECORATION_SPACING = 360
TREE_SPACING = 560
DECORATION_EDGE_PADDING = 24
DECORATION_MIN_GAP = 96
TREE_MIN_GAP = 180
STRIP_SEGMENT_OVERLAP = 1
SCENE_SCROLL_PX_PER_SEC = 24
SKY_TRANSPARENT_STOP = 0.2
SKY_STYLES = {
    "grassland": ("#d7f0ff", "#86c889", 58),
    "desert": ("#ffe7b8", "#d99b4a", 70),
    "snowfield": ("#f2fbff", "#b8d6f0", 62),
    "rainforest": ("#bde6d1", "#3f8b68", 74),
}
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
POMODORO_PANEL_WIDTH = 184
POMODORO_PANEL_HEIGHT = 58
POMODORO_PANEL_MARGIN = 12


@dataclass(frozen=True)
class DecorationPlacement:
    decoration_file: str
    frame_index: int
    x: float


@dataclass
class SceneStripSegment:
    strip_file: str
    scene: Scene
    segment_type: str
    width: int
    x: float
    seed: int
    decorations: list[DecorationPlacement]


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
        self.camera_x = 0.0
        self.pomodoro = PomodoroTimer()
        self.pet = PetState(
            x=24,
            y=self._ground_top() - PET_DISPLAY_SIZE,
            width=PET_DISPLAY_SIZE,
            height=PET_DISPLAY_SIZE,
            speed_px_per_sec=PET_SPEED_PX_PER_SEC,
            animation_fps=PET_ANIMATION_FPS,
        )
        self.weather = WeatherParticles(800, OVERLAY_HEIGHT)
        self.weather.set_weather(self.scene_cycle.weather)
        self.pet_sheet = QPixmap(str(ASSET_DIR / "pet_walk.png"))
        if not self.pet_sheet.isNull():
            self.pet.frame_count = max(1, self.pet_sheet.width() // PET_FRAME_SIZE)
        self.scene_strips: dict[str, QPixmap] = {}
        self.scene_decorations: dict[str, QPixmap] = {}
        self.decoration_frame_bottoms: dict[str, list[int]] = {}
        self.scene_strip_queue: list[SceneStripSegment] = []
        self.next_segment_id = 0
        self._load_scene_strips()
        self._load_scene_decorations()

        self._last_tick_ms: int | None = None

        self._position_above_taskbar()
        self._fill_scene_strip_queue(self.scene_cycle.scene)
        self._enable_click_through()
        self.pomodoro_panel = PomodoroPanel(self.pomodoro, self.scene_cycle)
        self._position_pomodoro_panel()
        self.pomodoro_panel.show()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(16)

    def _load_scene_strips(self) -> None:
        """只載入 SCENES 實際引用的 strip，保持素材 cache 精簡。"""
        strip_files = {
            strip_file
            for scene in SCENES
            for strip_file in (scene.strip_file, scene.transition_strip_file)
            if strip_file is not None
        }
        for strip_file in strip_files:
            self.scene_strips[strip_file] = QPixmap(str(ASSET_DIR / strip_file))

    def _load_scene_decorations(self) -> None:
        """只載入 SCENES 實際引用的 decoration spritesheet。"""
        decoration_files = {
            scene.decoration_file
            for scene in SCENES
        } | {
            scene.tree_file
            for scene in SCENES
        }
        for decoration_file in decoration_files:
            sheet = QPixmap(str(ASSET_DIR / decoration_file))
            self.scene_decorations[decoration_file] = sheet
            self.decoration_frame_bottoms[decoration_file] = self._decoration_frame_bottoms(sheet)

    def _advance_scene_strip_queue(self, delta_seconds: float) -> None:
        distance = SCENE_SCROLL_PX_PER_SEC * delta_seconds
        for segment in self.scene_strip_queue:
            segment.x -= distance

        while self.scene_strip_queue and self.scene_strip_queue[0].x + self.scene_strip_queue[0].width <= 0:
            self.scene_strip_queue.pop(0)

    def _schedule_scene_transition(self, previous_scene: Scene, scene: Scene) -> None:
        self._append_scene_strip_segment(previous_scene, previous_scene.strip_file, "normal")
        transition_file = self._transition_strip_file(previous_scene, scene)
        if transition_file is not None:
            self._append_scene_strip_segment(previous_scene, transition_file, "transition")
        self._append_scene_strip_segment(scene, scene.strip_file, "normal")
        self._append_scene_strip_segment(scene, scene.strip_file, "normal")

    def _fill_scene_strip_queue(self, scene: Scene) -> None:
        while self._scene_strip_queue_right_edge() < self.width() + self._strip_width(scene.strip_file):
            self._append_scene_strip_segment(scene, scene.strip_file, "normal")

    def _append_scene_strip_segment(self, scene: Scene, strip_file: str, segment_type: str) -> None:
        segment_id = self.next_segment_id
        self.next_segment_id += 1
        width = self._strip_width(strip_file)
        seed = self._segment_seed(scene, strip_file, segment_type, segment_id)
        self.scene_strip_queue.append(
            SceneStripSegment(
                strip_file,
                scene,
                segment_type,
                width,
                self._scene_strip_queue_right_edge(),
                seed,
                self._build_segment_decorations(scene, width, segment_type, seed),
            )
        )

    def _scene_strip_queue_right_edge(self) -> float:
        if not self.scene_strip_queue:
            return 0.0
        last_segment = self.scene_strip_queue[-1]
        return last_segment.x + last_segment.width

    def _strip_width(self, strip_file: str) -> int:
        strip = self.scene_strips.get(strip_file)
        if strip is None or strip.isNull():
            return max(1, self.width())
        return max(1, strip.width())

    def _segment_seed(self, scene: Scene, strip_file: str, segment_type: str, segment_id: int) -> int:
        text = f"{scene.key}:{strip_file}:{segment_type}:{segment_id}"
        seed = 0
        for char in text:
            seed = (seed * 131 + ord(char)) & 0xFFFFFFFF
        return seed

    def _build_segment_decorations(
        self,
        scene: Scene,
        segment_width: int,
        segment_type: str,
        seed: int,
    ) -> list[DecorationPlacement]:
        rng = random.Random(seed)
        placements: list[DecorationPlacement] = []
        tree_count = 0 if segment_type == "transition" else max(1, segment_width // TREE_SPACING)
        decoration_count = max(1, segment_width // DECORATION_SPACING)
        if segment_type == "transition":
            decoration_count = max(1, decoration_count // 2)

        self._add_decoration_placements(
            placements,
            scene.tree_file,
            segment_width,
            tree_count,
            TREE_MIN_GAP,
            rng,
        )
        self._add_decoration_placements(
            placements,
            scene.decoration_file,
            segment_width,
            decoration_count,
            DECORATION_MIN_GAP,
            rng,
        )
        return placements

    def _add_decoration_placements(
        self,
        placements: list[DecorationPlacement],
        decoration_file: str,
        segment_width: int,
        count: int,
        min_gap: int,
        rng: random.Random,
    ) -> None:
        sheet = self.scene_decorations.get(decoration_file)
        if sheet is None or sheet.isNull() or count <= 0:
            return

        frame_count = max(1, sheet.width() // DECORATION_FRAME_WIDTH)
        used_x: list[float] = []
        min_x = DECORATION_EDGE_PADDING
        max_x = max(min_x, segment_width - DECORATION_FRAME_WIDTH - DECORATION_EDGE_PADDING)
        for _ in range(count):
            x = self._decoration_x(min_x, max_x, min_gap, used_x, rng)
            if x is None:
                continue
            used_x.append(x)
            placements.append(
                DecorationPlacement(
                    decoration_file,
                    rng.randrange(frame_count),
                    x,
                )
            )

    def _decoration_x(
        self,
        min_x: int,
        max_x: int,
        min_gap: int,
        used_x: list[float],
        rng: random.Random,
    ) -> float | None:
        for _ in range(8):
            x = rng.uniform(min_x, max_x)
            if all(abs(x - used) >= min_gap for used in used_x):
                return x
        if not used_x:
            return rng.uniform(min_x, max_x)
        return None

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
        self.camera_x += SCENE_SCROLL_PX_PER_SEC * delta
        self._advance_scene_strip_queue(delta)
        if scene_changed and self.scene_cycle.previous_scene is not None:
            self._schedule_scene_transition(self.scene_cycle.previous_scene, self.scene_cycle.scene)
        self._fill_scene_strip_queue(self.scene_cycle.scene)
        visual_weather = self._visual_scene_weather()
        if visual_weather != self.weather.weather:
            self.weather.set_weather(visual_weather)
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
        scene = self._visual_scene()
        ground_top = self._ground_top()

        if self.scene_strip_queue:
            self._draw_sky(painter, scene, ground_top)
            self._draw_queued_ground(painter, ground_top)
            self._draw_queued_decorations(painter, ground_top)
        else:
            self._draw_sky(painter, scene, ground_top)
            self._draw_ground(painter, scene, ground_top)
            self._draw_decorations(painter, scene, ground_top)

        painter.fillRect(0, self.height() - 1, self.width(), 1, QColor("#202020"))

    def _draw_sky(self, painter: QPainter, scene, ground_top: int) -> None:
        """依場景顏色畫出由透明到淡色的天空漸變。"""
        top_color, bottom_color, max_alpha = self._sky_style(scene)
        gradient = QLinearGradient(0, 0, 0, ground_top)
        transparent_sky = QColor(top_color)
        transparent_sky.setAlpha(0)
        mid_sky = QColor(top_color)
        mid_sky.setAlpha(max_alpha // 2)
        opaque_sky = QColor(bottom_color)
        opaque_sky.setAlpha(max_alpha)
        gradient.setColorAt(0.0, transparent_sky)
        gradient.setColorAt(SKY_TRANSPARENT_STOP, transparent_sky)
        gradient.setColorAt(0.62, mid_sky)
        gradient.setColorAt(1.0, opaque_sky)
        painter.fillRect(0, 0, self.width(), ground_top, gradient)

    def _sky_style(self, scene) -> tuple[str, str, int]:
        """回傳指定場景使用的天空主色。"""
        return SKY_STYLES.get(scene.key, SKY_STYLES["grassland"])

    def _draw_ground(self, painter: QPainter, scene, ground_top: int) -> None:
        """以 camera_x 連續捲動地面 strip。"""
        painter.fillRect(0, ground_top, self.width(), self.height() - ground_top, QColor("#00000000"))
        # camera_x 持續累積；只有繪製 offset 取餘數，避免低速捲動被整數截斷。
        self._draw_strip(painter, scene.strip_file, ground_top)

    def _ground_top(self) -> int:
        """計算角色站立的地面上緣 y 座標。"""
        ground_height = GROUND_STRIP_HEIGHT
        height = self.height() if self.height() > ground_height else OVERLAY_HEIGHT
        return height - ground_height

    def _draw_queued_ground(self, painter: QPainter, ground_top: int) -> None:
        painter.fillRect(0, ground_top, self.width(), self.height() - ground_top, QColor("#00000000"))
        for segment in self.scene_strip_queue:
            if segment.x < self.width() and segment.x + segment.width > 0:
                self._draw_strip_segment(painter, segment, ground_top)

    def _draw_queued_decorations(self, painter: QPainter, ground_top: int) -> None:
        for segment in self.scene_strip_queue:
            if segment.x < self.width() and segment.x + segment.width > 0:
                painter.save()
                painter.setClipRect(QRect(int(segment.x), 0, segment.width, self.height()))
                self._draw_segment_decorations(painter, segment, ground_top)
                painter.restore()

    def _draw_strip_segment(
        self,
        painter: QPainter,
        segment: SceneStripSegment,
        ground_top: int,
    ) -> None:
        strip = self.scene_strips.get(segment.strip_file)
        if strip is None or strip.isNull():
            return

        left = math.floor(segment.x)
        right = math.ceil(segment.x + segment.width) + STRIP_SEGMENT_OVERLAP
        source_width = min(strip.width(), max(1, right - left))
        painter.save()
        painter.setClipRect(QRect(left, ground_top, source_width, self.height() - ground_top))
        painter.drawPixmap(
            QPointF(left, ground_top),
            strip,
            QRect(0, 0, source_width, strip.height()),
        )
        painter.restore()

    def _visual_scene(self) -> Scene:
        if not self.scene_strip_queue:
            return self.scene_cycle.scene

        screen_x = self.width() // 2
        for segment in self.scene_strip_queue:
            if segment.x <= screen_x < segment.x + segment.width:
                return segment.scene
        return self.scene_strip_queue[-1].scene

    def _visual_scene_weather(self) -> str:
        scene = self._visual_scene()
        return scene.weather_options[0]

    def _transition_strip_file(self, previous_scene, scene) -> str | None:
        transition_file = previous_scene.transition_strip_file
        if transition_file is None:
            return None
        expected_name = f"{previous_scene.key}_to_{scene.key}.png"
        if Path(transition_file).name != expected_name:
            return None
        if transition_file not in self.scene_strips:
            return None
        return transition_file

    def _draw_decorations(
        self,
        painter: QPainter,
        scene,
        ground_top: int,
        area_x: float = 0.0,
        area_width: int | None = None,
    ) -> None:
        """在地面邊緣保守地重複繪製目前地域的裝飾與樹木。"""
        if area_width is None:
            area_width = self.width()
        seed = self._segment_seed(scene, scene.strip_file, "normal", 0)
        decorations = self._build_segment_decorations(scene, area_width, "normal", seed)
        self._draw_decoration_placements(painter, decorations, area_x, ground_top)

    def _draw_segment_decorations(
        self,
        painter: QPainter,
        segment: SceneStripSegment,
        ground_top: int,
    ) -> None:
        self._draw_decoration_placements(painter, segment.decorations, segment.x, ground_top)

    def _draw_decoration_placements(
        self,
        painter: QPainter,
        decorations: list[DecorationPlacement],
        segment_x: float,
        ground_top: int,
    ) -> None:
        for decoration in decorations:
            sheet = self.scene_decorations.get(decoration.decoration_file)
            if sheet is None or sheet.isNull():
                continue

            frame_height = sheet.height()
            frame_bottoms = self.decoration_frame_bottoms.get(decoration.decoration_file, [])
            frame_index = min(decoration.frame_index, max(0, sheet.width() // DECORATION_FRAME_WIDTH - 1))
            source = QRect(frame_index * DECORATION_FRAME_WIDTH, 0, DECORATION_FRAME_WIDTH, frame_height)
            visible_bottom = (
                frame_bottoms[frame_index]
                if frame_index < len(frame_bottoms)
                else frame_height - 1
            )
            target_y = ground_top - visible_bottom - 1 + DECORATION_GROUND_OVERLAP
            painter.drawPixmap(QPointF(segment_x + decoration.x, target_y), sheet, source)

    def _decoration_frame_bottoms(self, sheet: QPixmap) -> list[int]:
        """回傳每個 decoration frame 最底部的不透明像素 y。"""
        if sheet.isNull():
            return []

        image = sheet.toImage()
        frame_count = max(1, sheet.width() // DECORATION_FRAME_WIDTH)
        bottoms: list[int] = []
        for frame_index in range(frame_count):
            left = frame_index * DECORATION_FRAME_WIDTH
            bottom = sheet.height() - 1
            for y in range(sheet.height() - 1, -1, -1):
                found = False
                for x in range(left, min(left + DECORATION_FRAME_WIDTH, sheet.width())):
                    if image.pixelColor(x, y).alpha() > 0:
                        found = True
                        break
                if found:
                    bottom = y
                    break
            bottoms.append(bottom)
        return bottoms

    def _draw_strip(self, painter: QPainter, strip_file: str, ground_top: int) -> None:
        """依捲動 offset 水平重複繪製一張 strip。"""
        strip = self.scene_strips.get(strip_file)
        if strip is None or strip.isNull():
            return

        offset = self.camera_x % strip.width()
        x = -offset
        while x < self.width():
            painter.drawPixmap(QPointF(x, ground_top), strip)
            x += strip.width()

    def _draw_weather(self, painter: QPainter) -> None:
        """依目前天氣繪製太陽、雨或雪。"""
        weather = self._visual_scene_weather()
        if weather == "sunny":
            painter.fillRect(self.width() - 76, 10, 18, 18, QColor("#ffd84d"))
            return

        ground_top = self._ground_top()
        if weather in {"rain", "heavy_rain"}:
            for particle in self.weather.particles:
                color = QColor("#4f8ed8" if weather == "rain" else "#6db7c7")
                color.setAlpha(self._gradient_alpha(particle.y, ground_top, 210))
                painter.setPen(color)
                painter.drawLine(
                    int(particle.x),
                    int(particle.y),
                    int(particle.x - 5),
                    int(particle.y + particle.length),
                )
        elif weather == "snow":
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
