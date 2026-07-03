from __future__ import annotations

"""桌面寵物角色的動畫與位置狀態。"""

from dataclasses import dataclass


@dataclass
class PetState:
    """保存角色目前座標、面向與走路動畫影格。"""

    x: float
    y: float
    width: int
    height: int
    speed_px_per_sec: float
    direction: int = 1
    frame_index: int = 0
    frame_count: int = 4
    animation_elapsed: float = 0.0
    animation_fps: float = 10.0

    def tick(self, delta_seconds: float, min_x: float, max_x: float) -> None:
        """更新角色位置與動畫影格。"""
        # v0.1.0 的 speed 是 0；保留邊界反向邏輯，方便未來版本恢復水平移動。
        self.x += self.direction * self.speed_px_per_sec * delta_seconds

        if self.x <= min_x:
            self.x = min_x
            self.direction = 1
        elif self.x >= max_x:
            self.x = max_x
            self.direction = -1

        self.animation_elapsed += delta_seconds
        frame_duration = 1.0 / self.animation_fps
        # 用 while 吃掉累積時間，避免掉幀時動畫速度變慢。
        while self.animation_elapsed >= frame_duration:
            self.animation_elapsed -= frame_duration
            self.frame_index = (self.frame_index + 1) % self.frame_count
