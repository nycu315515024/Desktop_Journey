"""核心邏輯的單元測試，避免 v0.1.0 行為在後續版本被改壞。"""

import unittest

from desktop_pet.assets import required_asset_paths
from desktop_pet.pet import PetState
from desktop_pet.pomodoro import PomodoroMode, PomodoroTimer
from desktop_pet.scenes import SCENES, SceneCycle
from desktop_pet.settings import ASSET_DIR, PET_SPEED_PX_PER_SEC
from desktop_pet.taskbar import fallback_taskbar_info
from desktop_pet.weather import WeatherParticles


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

    def test_scene_changes_after_duration(self):
        """到達場景時間後應切換到下一個場景。"""
        cycle = SceneCycle(scene_duration_seconds=5)
        first_scene = cycle.scene.key

        changed = cycle.tick(5)

        self.assertTrue(changed)
        self.assertNotEqual(cycle.scene.key, first_scene)

    def test_scene_transition_keeps_previous_scene_until_complete(self):
        """過渡完成前應保留 previous_scene 供畫面同時繪製新舊場景。"""
        cycle = SceneCycle(scene_duration_seconds=5, transition_seconds=2)
        first_scene = cycle.scene

        cycle.tick(5)

        self.assertEqual(cycle.previous_scene, first_scene)
        self.assertEqual(cycle.transition_progress, 0.0)

        cycle.tick(1)

        self.assertEqual(cycle.previous_scene, first_scene)
        self.assertAlmostEqual(cycle.transition_progress, 0.5)

        cycle.tick(1)

        self.assertIsNone(cycle.previous_scene)
        self.assertEqual(cycle.transition_progress, 1.0)

    def test_scene_weather_matches_biome_effects(self):
        """地域應直接決定輕量粒子效果。"""
        weather_by_scene = {
            scene.key: scene.weather_options
            for scene in SCENES
        }

        self.assertEqual(weather_by_scene["grassland"], ("rain",))
        self.assertEqual(weather_by_scene["desert"], ("sunny",))
        self.assertEqual(weather_by_scene["snowfield"], ("snow",))
        self.assertEqual(weather_by_scene["rainforest"], ("heavy_rain",))

    def test_scene_decorations_match_biomes(self):
        """每個地域應使用自己的裝飾與樹木 spritesheet。"""
        decoration_files = {
            scene.key: (scene.decoration_file, scene.tree_file)
            for scene in SCENES
        }

        self.assertEqual(
            decoration_files,
            {
                "grassland": (
                    "decorations/grassland_decorations.png",
                    "decorations/grassland_trees.png",
                ),
                "desert": (
                    "decorations/desert_decorations.png",
                    "decorations/desert_trees.png",
                ),
                "snowfield": (
                    "decorations/snowfield_decorations.png",
                    "decorations/snowfield_trees.png",
                ),
                "rainforest": (
                    "decorations/rainforest_decorations.png",
                    "decorations/rainforest_trees.png",
                ),
            },
        )

    def test_scene_transition_strips_match_cycle_order(self):
        """場景循環應優先使用對應的 A_to_B 過渡 strip。"""
        transition_files = {
            scene.key: scene.transition_strip_file
            for scene in SCENES
        }

        self.assertEqual(
            transition_files,
            {
                "grassland": "strips/grassland_to_desert.png",
                "desert": "strips/desert_to_snowfield.png",
                "snowfield": "strips/snowfield_to_rainforest.png",
                "rainforest": "strips/rainforest_to_grassland.png",
            },
        )


class AssetTests(unittest.TestCase):
    """確認場景啟動素材清單使用 strip 而非舊 tile。"""

    def test_required_scene_assets_use_strips(self):
        """場景素材應只包含地域 strip，且不再依賴 tile。"""
        asset_paths = required_asset_paths()
        scene_assets = {
            path.relative_to(ASSET_DIR).as_posix()
            for path in asset_paths
            if "strips" in path.parts
        }

        self.assertEqual(
            scene_assets,
            {
                "strips/desert.png",
                "strips/desert_to_snowfield.png",
                "strips/grassland.png",
                "strips/grassland_to_desert.png",
                "strips/rainforest.png",
                "strips/rainforest_to_grassland.png",
                "strips/snowfield.png",
                "strips/snowfield_to_rainforest.png",
            },
        )
        decoration_assets = {
            path.relative_to(ASSET_DIR).as_posix()
            for path in asset_paths
            if "decorations" in path.parts
        }

        self.assertEqual(
            decoration_assets,
            {
                "decorations/desert_decorations.png",
                "decorations/desert_trees.png",
                "decorations/grassland_decorations.png",
                "decorations/grassland_trees.png",
                "decorations/rainforest_decorations.png",
                "decorations/rainforest_trees.png",
                "decorations/snowfield_decorations.png",
                "decorations/snowfield_trees.png",
            },
        )
        self.assertFalse(any("tiles" in path.parts for path in asset_paths))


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

    def test_rainforest_rain_is_denser_than_grassland_rain(self):
        """雨林使用較密集但仍輕量的雨粒子。"""
        weather = WeatherParticles(width=200, height=100)

        weather.set_weather("rain")
        weather.tick(0.016)
        grassland_count = len(weather.particles)

        weather.set_weather("heavy_rain")
        weather.tick(0.016)

        self.assertEqual(grassland_count, 90)
        self.assertEqual(len(weather.particles), 130)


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
