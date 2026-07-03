from __future__ import annotations

"""場景資料與場景循環狀態。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scene:
    """描述一個 biome(生態域) 需要的 tile、天氣與番茄鐘色彩。"""

    key: str
    display_name: str
    surface_tile_file: str
    fill_tile_file: str
    weather_options: tuple[str, ...]
    pomodoro_color: str


SCENES: tuple[Scene, ...] = (
    # v0.1.0 先共用少量 tile，之後可在 v0.2.0 擴充為 chunk/strip streaming。
    Scene(
        "grassland",
        "Grassland",
        "tiles/edge_grass_dirt_bottom.png",
        "tiles/dirt.png",
        ("sunny", "rain"),
        "#3f8f4f",
    ),
    Scene(
        "desert",
        "Desert",
        "tiles/dirt.png",
        "tiles/dirt.png",
        ("sunny",),
        "#b8792a",
    ),
    Scene(
        "rainforest",
        "Rainforest",
        "tiles/edge_grass_dirt_bottom.png",
        "tiles/dirt.png",
        ("rain", "sunny"),
        "#27705a",
    ),
    Scene(
        "snowfield",
        "Snowfield",
        "tiles/edge_dirt_stone_bottom.png",
        "tiles/stone.png",
        ("snow", "sunny"),
        "#5f8fac",
    ),
)


class SceneCycle:
    """依固定時間切換場景，並保留過渡期間所需的前一場景。"""

    def __init__(
        self,
        scene_duration_seconds: float,
        transition_seconds: float = 2.5,
    ) -> None:
        self.scene_duration_seconds = scene_duration_seconds
        self.transition_seconds = transition_seconds
        self.scene_index = 0
        self.weather_index = 0
        self.elapsed_seconds = 0.0
        self.previous_scene_index: int | None = None
        self.transition_elapsed_seconds = 0.0

    @property
    def scene(self) -> Scene:
        """目前正在進入或已完成切換的場景。"""
        return SCENES[self.scene_index]

    @property
    def previous_scene(self) -> Scene | None:
        """過渡期間的舊場景；沒有過渡時回傳 None。"""
        if self.previous_scene_index is None:
            return None
        return SCENES[self.previous_scene_index]

    @property
    def transition_progress(self) -> float:
        """場景過渡進度，範圍為 0.0 到 1.0。"""
        if self.previous_scene_index is None:
            return 1.0
        if self.transition_seconds <= 0:
            return 1.0
        return min(1.0, self.transition_elapsed_seconds / self.transition_seconds)

    @property
    def weather(self) -> str:
        """依目前場景挑選天氣。"""
        options = self.scene.weather_options
        return options[self.weather_index % len(options)]

    def tick(self, delta_seconds: float) -> bool:
        """推進場景時間；發生場景切換時回傳 True。"""
        # previous_scene_index 只在過渡期間保留，讓畫面能同時畫舊場景與新場景。
        if self.previous_scene_index is not None:
            self.transition_elapsed_seconds += delta_seconds
            if self.transition_progress >= 1.0:
                self.previous_scene_index = None
                self.transition_elapsed_seconds = 0.0

        self.elapsed_seconds += delta_seconds
        if self.elapsed_seconds < self.scene_duration_seconds:
            return False

        self.elapsed_seconds %= self.scene_duration_seconds
        self.previous_scene_index = self.scene_index
        self.transition_elapsed_seconds = 0.0
        self.scene_index = (self.scene_index + 1) % len(SCENES)
        self.weather_index = (self.weather_index + 1) % len(self.scene.weather_options)
        return True
