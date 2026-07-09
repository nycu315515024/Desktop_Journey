from __future__ import annotations

"""Scene data and the v0.2.0 strip streaming model."""

from dataclasses import dataclass
import random


@dataclass(frozen=True)
class Scene:
    """One biome and the tile ids used by its ground strips."""

    key: str
    display_name: str
    surface_tile_id: str
    fill_tile_id: str
    decor_tile_ids: tuple[str, ...]
    strip_template_ids: tuple[str, ...]
    weather_options: tuple[str, ...]
    pomodoro_color: str


@dataclass(frozen=True)
class DecorPlacement:
    """One decor prop inside a 64px scene strip."""

    tile_id: str
    local_x: int


@dataclass(frozen=True)
class StripTemplate:
    """Fixed decor composition for a streamed scene strip."""

    template_id: str
    scene_key: str
    placements: tuple[DecorPlacement, ...]


@dataclass(frozen=True)
class SceneStrip:
    """A fixed-width strip in the streamed ground queue."""

    scene_key: str
    seed: int
    template_id: str


SCENES: tuple[Scene, ...] = (
    Scene(
        "grassland",
        "Grassland",
        "grass_edge",
        "dirt",
        ("grass_clump", "flower", "pebble"),
        ("grass_plain", "grass_flower_patch", "grass_stone_cluster"),
        ("sunny", "rain"),
        "#3f8f4f",
    ),
    Scene(
        "desert",
        "Desert",
        "desert",
        "desert",
        ("cactus_small", "dry_grass", "pebble"),
        ("desert_plain", "desert_cactus_cluster", "desert_dry_grass_patch"),
        ("sunny",),
        "#b8792a",
    ),
    Scene(
        "snowfield",
        "Snowfield",
        "snow_edge",
        "snow",
        ("snow_pile", "pebble"),
        ("snow_plain", "snow_drift", "snow_rock_cluster"),
        ("snow", "sunny"),
        "#5f8fac",
    ),
)

SCENES_BY_KEY = {scene.key: scene for scene in SCENES}

STRIP_TEMPLATES: tuple[StripTemplate, ...] = (
    StripTemplate("grass_plain", "grassland", ()),
    StripTemplate(
        "grass_flower_patch",
        "grassland",
        (
            DecorPlacement("grass_clump", 4),
            DecorPlacement("flower", 26),
            DecorPlacement("grass_clump", 46),
        ),
    ),
    StripTemplate(
        "grass_stone_cluster",
        "grassland",
        (
            DecorPlacement("pebble", 14),
            DecorPlacement("grass_clump", 30),
            DecorPlacement("pebble", 42),
        ),
    ),
    StripTemplate("desert_plain", "desert", ()),
    StripTemplate(
        "desert_cactus_cluster",
        "desert",
        (
            DecorPlacement("cactus_small", 8),
            DecorPlacement("pebble", 28),
            DecorPlacement("dry_grass", 42),
        ),
    ),
    StripTemplate(
        "desert_dry_grass_patch",
        "desert",
        (
            DecorPlacement("dry_grass", 10),
            DecorPlacement("dry_grass", 28),
            DecorPlacement("pebble", 46),
        ),
    ),
    StripTemplate("snow_plain", "snowfield", ()),
    StripTemplate(
        "snow_drift",
        "snowfield",
        (
            DecorPlacement("snow_pile", 8),
            DecorPlacement("snow_pile", 30),
            DecorPlacement("pebble", 46),
        ),
    ),
    StripTemplate(
        "snow_rock_cluster",
        "snowfield",
        (
            DecorPlacement("pebble", 12),
            DecorPlacement("snow_pile", 28),
            DecorPlacement("pebble", 42),
        ),
    ),
)
STRIP_TEMPLATES_BY_ID = {template.template_id: template for template in STRIP_TEMPLATES}

TEMPLATE_BUCKETS_BY_SCENE: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "grassland": (("grass_plain",), ("grass_flower_patch",), ("grass_stone_cluster",)),
    "desert": (("desert_plain",), ("desert_dry_grass_patch",), ("desert_cactus_cluster",)),
    "snowfield": (("snow_plain",), ("snow_drift",), ("snow_rock_cluster",)),
}


def choose_strip_template(scene_key: str, seed: int) -> str:
    """Choose a strip template with 50/30/20 plain/light/feature density."""
    plain, light, feature = TEMPLATE_BUCKETS_BY_SCENE[scene_key]
    rng = random.Random(seed)
    roll = rng.random()
    if roll < 0.5:
        return rng.choice(plain)
    if roll < 0.8:
        return rng.choice(light)
    return rng.choice(feature)


class SceneCycle:
    """Cycle scenes by streaming fixed-width strips into the viewport."""

    def __init__(
        self,
        scene_duration_seconds: float,
        strip_count: int = 18,
        strip_width_px: int = 64,
    ) -> None:
        self.scene_duration_seconds = scene_duration_seconds
        self.strip_width_px = strip_width_px
        self.scene_index = 0
        self.weather_index = 0
        self.elapsed_seconds = 0.0
        self.stream_offset_px = 0.0
        self.next_strip_seed = 0
        self.strips = [self._new_strip(self.scene.key) for _ in range(strip_count)]

    @property
    def scene(self) -> Scene:
        """The scene used for new strips and weather state."""
        return SCENES[self.scene_index]

    @property
    def weather(self) -> str:
        """Current weather option for the active scene."""
        options = self.scene.weather_options
        return options[self.weather_index % len(options)]

    def tick(self, delta_seconds: float) -> bool:
        """Advance scene timing and return True when new strips should change biome."""
        self.elapsed_seconds += delta_seconds
        if self.elapsed_seconds < self.scene_duration_seconds:
            return False

        if self.scene_duration_seconds > 0:
            self.elapsed_seconds %= self.scene_duration_seconds
        else:
            self.elapsed_seconds = 0.0

        self.scene_index = (self.scene_index + 1) % len(SCENES)
        self.weather_index = (self.weather_index + 1) % len(self.scene.weather_options)
        return True

    def advance_stream(self, distance_px: float) -> int:
        """Scroll strips left and append new active-scene strips from the right."""
        if distance_px <= 0 or self.strip_width_px <= 0:
            return 0

        self.stream_offset_px += distance_px
        appended = 0
        while self.stream_offset_px >= self.strip_width_px:
            self.stream_offset_px -= self.strip_width_px
            if self.strips:
                self.strips.pop(0)
            self.strips.append(self._new_strip(self.scene.key))
            appended += 1
        return appended

    def _new_strip(self, scene_key: str) -> SceneStrip:
        strip = SceneStrip(
            scene_key,
            self.next_strip_seed,
            choose_strip_template(scene_key, self.next_strip_seed),
        )
        self.next_strip_seed += 1
        return strip
