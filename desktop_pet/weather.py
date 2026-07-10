from __future__ import annotations

"""簡易天氣粒子系統，負責雨與雪的座標更新。"""

from dataclasses import dataclass
from random import Random


@dataclass
class Particle:
    """單一雨滴或雪花粒子的運動狀態。"""

    x: float
    y: float
    speed_y: float
    drift_x: float
    length: int


class WeatherParticles:
    """依目前天氣維持固定數量的粒子。"""

    def __init__(self, width: int, height: int, seed: int = 7) -> None:
        """建立粒子系統；固定 seed 讓測試與原型效果穩定。"""
        self.width = width
        self.height = height
        self.random = Random(seed)
        self.particles: list[Particle] = []
        self.weather = "sunny"

    def set_bounds(self, width: int, height: int) -> None:
        """更新粒子活動範圍，通常在 overlay 尺寸變動時呼叫。"""
        self.width = width
        self.height = height

    def set_weather(self, weather: str) -> None:
        """切換天氣種類，並清空舊粒子避免不同效果混在一起。"""
        if weather == self.weather:
            return
        self.weather = weather
        self.particles.clear()

    def tick(self, delta_seconds: float) -> None:
        """推進所有粒子位置，超出範圍的粒子會從上方重生。"""
        target = 0
        if self.weather == "rain":
            target = 90
        elif self.weather == "heavy_rain":
            target = 130
        elif self.weather == "snow":
            target = 55

        # 粒子數固定，避免每幀建立過多物件造成 overlay 動畫不穩。
        while len(self.particles) < target:
            self.particles.append(self._new_particle())
        if len(self.particles) > target:
            del self.particles[target:]

        for particle in self.particles:
            particle.x += particle.drift_x * delta_seconds
            particle.y += particle.speed_y * delta_seconds
            if particle.y > self.height or particle.x < -20 or particle.x > self.width + 20:
                replacement = self._new_particle()
                particle.x = replacement.x
                particle.y = -replacement.length
                particle.speed_y = replacement.speed_y
                particle.drift_x = replacement.drift_x
                particle.length = replacement.length

    def _new_particle(self) -> Particle:
        """依目前天氣建立一顆新粒子。"""
        x = self.random.uniform(0, max(1, self.width))
        y = self.random.uniform(-self.height, 0)
        if self.weather == "snow":
            return Particle(
                x=x,
                y=y,
                speed_y=self.random.uniform(18, 42),
                drift_x=self.random.uniform(-14, 14),
                length=2,
            )
        if self.weather == "heavy_rain":
            return Particle(
                x=x,
                y=y,
                speed_y=self.random.uniform(250, 360),
                drift_x=self.random.uniform(-80, -35),
                length=self.random.randint(10, 16),
            )
        return Particle(
            x=x,
            y=y,
            speed_y=self.random.uniform(230, 340),
            drift_x=self.random.uniform(-90, -45),
            length=self.random.randint(8, 14),
        )
