import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white, smoothstep


class RoomTunnel(RoomEffect):
    """You fly down a neon tunnel whose mouth is the PC: rings rush outward through the
    room faster with the bass, spokes spin with the mids, and every kick sends a bright
    ring out in front of the others."""

    NAME = "Room Tunnel"

    class Config(RoomEffect.Config):
        spokes: CoercedInt = Field(8, description="Spokes of the tunnel", ge=2, le=16)

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._flow = 0.0
        self._spin = 0.0
        hub_x, hub_y = self.hub
        dx, dy = self.x - hub_x, (self.y - hub_y) * 1.3
        self._radius = np.hypot(dx, dy)
        self._angle = np.arctan2(dy, dx)

    @override
    def draw(self, dt: float) -> FloatArray:
        self._flow += dt * (2.0 + 6.0 * self.mood[0] + 3.0 * self.energy)
        self._spin += dt * (0.7 + 2.0 * self.mood[1])
        r = self._radius
        rings = 0.5 + 0.5 * np.sin(r * 16.0 - self._flow)
        spokes = 0.5 + 0.5 * np.sin(self._angle * self.config.spokes + self._spin)
        neon = smoothstep(0.3, 0.9, rings) * (0.3 + 0.7 * spokes)
        # Down the tunnel the colors slide along the gradient
        index = (r * 0.8 - self._flow * 0.03 + 0.2 * spokes) % 1
        lit = (
            self.color(index)
            * (0.05 + 0.95 * neon * (0.5 + 0.5 * self.energy))[:, None]
        )
        # A kick sends one bright ring ahead of the others
        shock = bump(r - (1 - self.kick) * 1.1, 0.09) * self.kick
        return mix_white(lit, 0.7 * shock)
