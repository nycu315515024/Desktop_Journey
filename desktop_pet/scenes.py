from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Scene:
    key: str
    display_name: str
    tile_file: str
    weather_options: tuple[str, ...]
    pomodoro_color: str


SCENES: tuple[Scene, ...] = (
    Scene("grassland", "Grassland", "grassland.png", ("sunny", "rain"), "#3f8f4f"),
    Scene("desert", "Desert", "desert.png", ("sunny",), "#b8792a"),
    Scene("rainforest", "Rainforest", "rainforest.png", ("rain", "sunny"), "#27705a"),
    Scene("snowfield", "Snowfield", "snowfield.png", ("snow", "sunny"), "#5f8fac"),
)


class SceneCycle:
    def __init__(self, scene_duration_seconds: float) -> None:
        self.scene_duration_seconds = scene_duration_seconds
        self.scene_index = 0
        self.weather_index = 0
        self.elapsed_seconds = 0.0

    @property
    def scene(self) -> Scene:
        return SCENES[self.scene_index]

    @property
    def weather(self) -> str:
        options = self.scene.weather_options
        return options[self.weather_index % len(options)]

    def tick(self, delta_seconds: float) -> bool:
        self.elapsed_seconds += delta_seconds
        if self.elapsed_seconds < self.scene_duration_seconds:
            return False

        self.elapsed_seconds %= self.scene_duration_seconds
        self.scene_index = (self.scene_index + 1) % len(SCENES)
        self.weather_index = (self.weather_index + 1) % len(self.scene.weather_options)
        return True
