"""核心邏輯的單元測試，避免 v0.1.0 行為在後續版本被改壞。"""

import unittest

from desktop_pet.assets import PET_SPRITE_FILE, TILE_RECTS, TILES_ATLAS_FILE, required_asset_paths
from desktop_pet.pet import PetState
from desktop_pet.pomodoro import PomodoroMode, PomodoroTimer
from desktop_pet.scenes import SCENES, STRIP_TEMPLATES_BY_ID, SceneCycle, SceneStrip
from desktop_pet.settings import ASSET_DIR, PET_FRAME_SIZE, PET_SPEED_PX_PER_SEC, SCENE_DURATION_SEC
from desktop_pet.taskbar import fallback_taskbar_info
from desktop_pet.weather import WeatherParticles
from desktop_pet.window import DECOR_DRAW_HEIGHT, GROUND_TILE_LAYERS, TILE_DRAW_SIZE, strip_decor_layout


class PomodoroTimerTests(unittest.TestCase):
    """測試番茄鐘模式切換與重設行為。"""

    def test_switches_from_work_to_break_when_time_expires(self):
        """工作倒數歸零後應切到休息，且保持 running。"""
        timer = PomodoroTimer(work_seconds=3, break_seconds=2)
        timer.toggle()

        timer.tick(3)

        self.assertEqual(timer.mode, PomodoroMode.BREAK)
        self.assertEqual(timer.remaining_seconds, 2)
        self.assertTrue(timer.running)

    def test_reset_keeps_current_mode_and_stops_timer(self):
        """重設只重設目前模式，不強制切回工作模式。"""
        timer = PomodoroTimer(work_seconds=3, break_seconds=2)
        timer.toggle()
        timer.tick(3)

        timer.reset()

        self.assertEqual(timer.mode, PomodoroMode.BREAK)
        self.assertEqual(timer.remaining_seconds, 2)
        self.assertFalse(timer.running)


class PetStateTests(unittest.TestCase):
    """測試角色位置與動畫影格推進。"""

    def test_pet_turns_around_at_right_edge(self):
        """保留未來角色水平移動時需要的邊界反向邏輯。"""
        pet = PetState(x=8, y=0, width=4, height=4, speed_px_per_sec=10)

        pet.tick(1, min_x=0, max_x=10)

        self.assertEqual(pet.x, 10)
        self.assertEqual(pet.direction, -1)

    def test_pet_animation_advances_at_configured_rate(self):
        """動畫應依設定 fps 推進影格。"""
        pet = PetState(
            x=0,
            y=0,
            width=4,
            height=4,
            speed_px_per_sec=0,
            frame_count=4,
            animation_fps=10,
        )

        pet.tick(0.21, min_x=0, max_x=10)

        self.assertEqual(pet.frame_index, 2)

    def test_current_pet_speed_keeps_character_in_place(self):
        """v0.1.0 角色應固定原地走路。"""
        pet = PetState(x=24, y=0, width=4, height=4, speed_px_per_sec=PET_SPEED_PX_PER_SEC)

        pet.tick(1, min_x=0, max_x=100)

        self.assertEqual(pet.x, 24)


class SceneCycleTests(unittest.TestCase):
    """測試場景循環與過渡狀態。"""

    def test_configured_scene_duration_is_at_least_20_seconds(self):
        self.assertGreaterEqual(SCENE_DURATION_SEC, 20)

    def test_scene_order_starts_with_grassland_desert_snowfield(self):
        self.assertEqual(tuple(scene.key for scene in SCENES), ("grassland", "desert", "snowfield"))

    def test_scenes_define_decor_tile_ids(self):
        decor_by_scene = {scene.key: scene.decor_tile_ids for scene in SCENES}

        self.assertEqual(decor_by_scene["grassland"], ("grass_clump", "flower", "pebble"))
        self.assertEqual(decor_by_scene["desert"], ("cactus_small", "dry_grass", "pebble"))
        self.assertEqual(decor_by_scene["snowfield"], ("snow_pile", "pebble"))

    def test_scenes_define_strip_template_ids(self):
        templates_by_scene = {scene.key: scene.strip_template_ids for scene in SCENES}

        self.assertEqual(
            templates_by_scene["grassland"],
            ("grass_plain", "grass_flower_patch", "grass_stone_cluster"),
        )
        self.assertEqual(
            templates_by_scene["desert"],
            ("desert_plain", "desert_cactus_cluster", "desert_dry_grass_patch"),
        )
        self.assertEqual(
            templates_by_scene["snowfield"],
            ("snow_plain", "snow_drift", "snow_rock_cluster"),
        )

    def test_scene_decor_tile_ids_exist_in_atlas_map(self):
        for scene in SCENES:
            for tile_id in scene.decor_tile_ids:
                self.assertIn(tile_id, TILE_RECTS)

    def test_scene_templates_use_scene_decor_tiles(self):
        decor_by_scene = {scene.key: scene.decor_tile_ids for scene in SCENES}

        for template in STRIP_TEMPLATES_BY_ID.values():
            for placement in template.placements:
                self.assertIn(placement.tile_id, decor_by_scene[template.scene_key])
                self.assertIn(placement.tile_id, TILE_RECTS)

    def test_scene_strip_has_seed_and_template_id(self):
        strip = SceneStrip("grassland", seed=7, template_id="grass_plain")

        self.assertEqual(strip.seed, 7)
        self.assertEqual(strip.template_id, "grass_plain")

    def test_scene_changes_after_duration(self):
        """到達場景時間後應切換到下一個場景。"""
        cycle = SceneCycle(scene_duration_seconds=5)
        first_scene = cycle.scene.key

        changed = cycle.tick(5)

        self.assertTrue(changed)
        self.assertNotEqual(cycle.scene.key, first_scene)

    def test_scene_cycle_uses_streamed_strips_without_transition_state(self):
        """場景切換應交給 strip queue，而不是 previous_scene / transition_progress。"""
        cycle = SceneCycle(scene_duration_seconds=5, strip_count=3)

        cycle.tick(5)

        self.assertFalse(hasattr(cycle, "previous_scene"))
        self.assertFalse(hasattr(cycle, "transition_progress"))
        self.assertTrue(all(strip.scene_key == "grassland" for strip in cycle.strips))

        cycle.advance_stream(cycle.strip_width_px)

        self.assertEqual(cycle.strips[-1].scene_key, cycle.scene.key)
        self.assertEqual(cycle.strips[0].scene_key, "grassland")

    def test_stream_offset_keeps_partial_strip_scroll(self):
        """不足一個 strip 寬度的 scroll 只累積 offset，不替換 queue。"""
        cycle = SceneCycle(scene_duration_seconds=5, strip_count=2, strip_width_px=40)
        initial = tuple(cycle.strips)

        cycle.advance_stream(15)

        self.assertEqual(tuple(cycle.strips), initial)
        self.assertEqual(cycle.stream_offset_px, 15)

    def test_advance_stream_appends_strip_with_next_seed(self):
        cycle = SceneCycle(scene_duration_seconds=5, strip_count=2, strip_width_px=40)
        first_next_seed = cycle.next_strip_seed

        cycle.advance_stream(40)

        self.assertEqual(cycle.strips[-1].seed, first_next_seed)
        self.assertEqual(cycle.next_strip_seed, first_next_seed + 1)

    def test_new_strips_receive_valid_templates(self):
        cycle = SceneCycle(scene_duration_seconds=5, strip_count=20, strip_width_px=64)

        for strip in cycle.strips:
            self.assertIn(strip.template_id, STRIP_TEMPLATES_BY_ID)
            self.assertEqual(STRIP_TEMPLATES_BY_ID[strip.template_id].scene_key, strip.scene_key)

    def test_strip_template_layout_is_stable(self):
        first = strip_decor_layout("grass_flower_patch", strip_width_px=64)
        second = strip_decor_layout("grass_flower_patch", strip_width_px=64)

        self.assertEqual(first, second)
        self.assertEqual(first, (("grass_clump", 4), ("flower", 26), ("grass_clump", 46)))
        self.assertTrue(all(0 <= x <= 64 - DECOR_DRAW_HEIGHT for _tile_id, x in first))

    def test_plain_strip_template_has_no_decor(self):
        self.assertEqual(strip_decor_layout("grass_plain", strip_width_px=64), ())

    def test_decor_height_matches_ground_height(self):
        self.assertEqual(DECOR_DRAW_HEIGHT, GROUND_TILE_LAYERS * TILE_DRAW_SIZE)


class AssetTests(unittest.TestCase):
    """驗證 v0.2.0 的素材收斂規則。"""

    def test_required_assets_are_single_pet_and_single_tile_atlas(self):
        paths = tuple(path.relative_to(ASSET_DIR).as_posix() for path in required_asset_paths())

        self.assertEqual(paths, (PET_SPRITE_FILE, TILES_ATLAS_FILE))

    def test_character_sprite_contains_25_frames(self):
        from PySide6.QtGui import QImage

        image = QImage(str(ASSET_DIR / PET_SPRITE_FILE))

        self.assertFalse(image.isNull())
        self.assertEqual(image.height(), PET_FRAME_SIZE)
        self.assertEqual(image.width() // PET_FRAME_SIZE, 25)

    def test_character_walk_cycle_starts_and_ends_on_same_frame(self):
        from PySide6.QtGui import QImage

        image = QImage(str(ASSET_DIR / PET_SPRITE_FILE))
        first = image.copy(0, 0, PET_FRAME_SIZE, PET_FRAME_SIZE)
        last = image.copy(24 * PET_FRAME_SIZE, 0, PET_FRAME_SIZE, PET_FRAME_SIZE)

        for x in range(PET_FRAME_SIZE):
            for y in range(PET_FRAME_SIZE):
                self.assertEqual(first.pixel(x, y), last.pixel(x, y))

    def test_character_sprite_uses_hatch_walking_right_source(self):
        from scripts.build_pixel_guy_sprite import SOURCE

        self.assertEqual(SOURCE.name, "walking-right.png")
        self.assertTrue(SOURCE.exists())

    def test_character_sprite_removes_hatch_chroma_background(self):
        from PySide6.QtGui import QImage

        image = QImage(str(ASSET_DIR / PET_SPRITE_FILE))

        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        for x in range(image.width()):
            for y in range(image.height()):
                color = image.pixelColor(x, y)
                self.assertFalse(color.red() > 220 and color.blue() > 180 and color.green() < 80)

    def test_legacy_runtime_asset_files_are_not_kept(self):
        self.assertFalse((ASSET_DIR / "pet_walk.png").exists())
        self.assertFalse((ASSET_DIR / "pixel_guy_001_strolling_in_place.png").exists())
        self.assertFalse((ASSET_DIR / "tiles").exists())

    def test_assets_directory_only_keeps_single_pet_and_tile_pngs(self):
        png_names = sorted(path.name for path in ASSET_DIR.glob("*.png"))

        self.assertEqual(png_names, sorted((PET_SPRITE_FILE, TILES_ATLAS_FILE)))

    def test_tile_atlas_rects_include_accent_pixels(self):
        from PySide6.QtGui import QImage

        image = QImage(str(ASSET_DIR / TILES_ATLAS_FILE))

        self.assertFalse(image.isNull())
        for tile_id in ("dirt", "grass_edge", "stone", "stone_edge", "desert", "snow", "snow_edge"):
            rect = TILE_RECTS[tile_id]
            colors = {
                image.pixelColor(x, y).rgba()
                for x in range(rect.x, rect.x + rect.width)
                for y in range(rect.y, rect.y + rect.height)
                if image.pixelColor(x, y).alpha() > 0
            }
            self.assertGreater(len(colors), 4)

    def test_desert_and_snow_tile_colors_match_requested_palette(self):
        from PySide6.QtGui import QImage

        image = QImage(str(ASSET_DIR / TILES_ATLAS_FILE))

        expected = {
            "desert": ("#edcdaf", "#a6907a"),
            "snow": ("#f0ecec", "#ecedf0"),
        }
        for tile_id, (top_color, bottom_color) in expected.items():
            rect = TILE_RECTS[tile_id]
            self.assertEqual(image.pixelColor(rect.x + 3, rect.y + 3).name(), top_color)
            self.assertEqual(image.pixelColor(rect.x + 3, rect.y + 20).name(), bottom_color)


class WeatherTests(unittest.TestCase):
    """測試天氣粒子數量與切換行為。"""

    def test_weather_particle_count_matches_weather_type(self):
        """雨天、晴天應維持各自預期的粒子數。"""
        weather = WeatherParticles(width=200, height=100)

        weather.set_weather("rain")
        weather.tick(0.016)
        self.assertEqual(len(weather.particles), 90)

        weather.set_weather("sunny")
        weather.tick(0.016)
        self.assertEqual(len(weather.particles), 0)


class TaskbarTests(unittest.TestCase):
    """測試無法呼叫 Windows API 時的工作列 fallback。"""

    def test_fallback_taskbar_uses_bottom_edge(self):
        """fallback 會假設工作列在螢幕底部。"""
        taskbar = fallback_taskbar_info(1920, 1080)

        self.assertEqual(taskbar.edge, "bottom")
        self.assertTrue(taskbar.supported)
        self.assertEqual(taskbar.rect.bottom, 1080)


if __name__ == "__main__":
    unittest.main()
