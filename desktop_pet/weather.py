from __future__ import annotations

from dataclasses import dataclass
from random import Random


@dataclass
class Particle:
    x: float
    y: float
    speed_y: float
    drift_x: float
    length: int


class WeatherParticles:
    def __init__(self, width: int, height: int, seed: int = 7) -> None:
        self.width = width
        self.height = height
        self.random = Random(seed)
        self.particles: list[Particle] = []
        self.weather = "sunny"

    def set_bounds(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

    def set_weather(self, weather: str) -> None:
        if weather == self.weather:
            return
        self.weather = weather
        self.particles.clear()

    def tick(self, delta_seconds: float) -> None:
        target = 0
        if self.weather == "rain":
            target = 90
        elif self.weather == "snow":
            target = 55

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
        return Particle(
            x=x,
            y=y,
            speed_y=self.random.uniform(230, 340),
            drift_x=self.random.uniform(-90, -45),
            length=self.random.randint(8, 14),
        )
