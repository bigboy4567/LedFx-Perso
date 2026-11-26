import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import ROOM_HEIGHT
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white

# Where the lasers are mounted (x, y) and where each points at rest (radians, 0 to the right):
# over the PC on the wall pointing down, at the keyboard's corner pointing up and across,
# and at the foot of the PC pointing up
MOUNTS = (
    (0.82, ROOM_HEIGHT, -1.57),
    (0.0, 0.02, 0.5),
    (0.82, 0.0, 1.57),
)
BEAMS = 7
# How thick a beam is, in desk widths, and how far it carries
THICKNESS = 0.03
REACH = 1.8
# The share of each beat the lasers are lit for: they cut out before the next
GATE = 0.72
PATTERNS = 4


class RoomLasers(RoomEffect):
    """A laser show: three mounts throw fans of sharp beams across the room that open and
    close, spin, cross each other and scan, a new pattern every bar, cutting in and out
    in time with the beat, in colors that change with each bar and white where they cross."""

    NAME = "Room Lasers"

    class Config(RoomEffect.Config):
        spread: CoercedFloat = Field(
            1.0, description="How wide the fans open", ge=0.4, le=2.0
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._offset = np.arange(BEAMS) - (BEAMS - 1) / 2
        # What each mount sees of each LED
        self._seen = []
        for mount_x, mount_y, _ in MOUNTS:
            dx, dy = self.x - mount_x, self.y - mount_y
            self._seen.append((dx, dy))

    def _angles(self, pattern: int, aim: float, way: float) -> FloatArray:
        """The direction of each beam of a mount, in a pattern of the show."""
        spread = self.config.spread
        beam = self._offset
        cycle = self.cycle
        if pattern == 0:
            # A fan opening and closing
            return (
                aim
                + beam * (0.05 + 0.17 * (0.5 + 0.5 * np.sin(np.pi * cycle))) * spread
            )
        if pattern == 1:
            # The fan spinning round
            return aim + beam * 0.2 * spread + way * cycle * 0.7
        if pattern == 2:
            # Neighbouring beams sweeping against each other
            return (
                aim
                + beam * 0.15 * spread
                + np.where(self._offset % 2 == 0, 1, -1)
                * 0.6
                * np.sin(np.pi * cycle / 2)
            )
        # One beam running along the fan, the others held back
        return aim + beam * 0.2 * spread

    @override
    def draw(self, dt: float) -> FloatArray:
        number = self.beat_number
        pattern = (number // 4) % PATTERNS
        gate = self.beat_phase < GATE
        pixels = np.zeros((self.size, 3))
        crossing = np.zeros(self.size)
        for mount, (dx_dy, (_, _, aim)) in enumerate(
            zip(self._seen, MOUNTS, strict=True)
        ):
            dx, dy = dx_dy
            angles = self._angles(pattern, aim, 1.0 if mount % 2 == 0 else -1.0)
            lit = np.ones(BEAMS)
            if pattern == 3:
                lit = (np.arange(BEAMS) == int(self.cycle * 2) % BEAMS).astype(float)
            # How far along each beam and how far off it every LED is, for every beam
            along = dx[:, None] * np.cos(angles) + dy[:, None] * np.sin(angles)
            across = np.abs(dx[:, None] * np.sin(angles) - dy[:, None] * np.cos(angles))
            beam = (
                (along > 0)
                * bump(across, THICKNESS)
                * np.exp(-np.maximum(along, 0) / REACH)
                * lit
            )
            # Each LED shows the strongest beam of the mount, in that beam's color
            level = beam.max(axis=1)
            hues = (
                mount * 0.33 + np.arange(BEAMS) / BEAMS * 0.4 + number // 4 * 0.11
            ) % 1
            shown = self.color(hues)[beam.argmax(axis=1)] * level[:, None]
            pixels = np.maximum(pixels, shown)
            crossing += level > 0.45
        pixels = pixels * (1.0 if gate else 0.12) + self.color(self.x) * 0.03
        # Where beams from two mounts meet, white; and a flash on every kick
        return mix_white(pixels, 0.7 * (crossing >= 2) + 0.25 * self.kick * gate)
