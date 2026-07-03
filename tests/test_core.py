"""核心邏輯的單元測試，避免 v0.1.0 行為在後續版本被改壞。"""

import unittest

from desktop_pet.pet import PetState
from desktop_pet.pomodoro import PomodoroMode, PomodoroTimer
from desktop_pet.scenes import SceneCycle
from desktop_pet.settings import PET_SPEED_PX_PER_SEC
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
