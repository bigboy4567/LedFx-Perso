import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, Color
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.audio import AudioAnalysisSource
from ledfx.effects.utils.corsair import (
    CorsairEffect,
    DrumLatch,
    keyboard_layout,
    keyboard_rows,
)
from ledfx.effects.utils.custom import (
    HAT,
    KICK,
    SNARE,
    FloatArray,
    IntArray,
    color_array,
)

# Runners at once, at most; a runner's tail, as a share of the board's width
MAX_RUNNERS = 12
TAIL = 0.3
# The kick runs along the front row, the snare a middle row, the hats the top row of keys
LANES = {KICK: 0, SNARE: 1, HAT: 2}


class KeyLanes(CorsairEffect):
    NAME = "Key Lanes"

    class Config(CorsairEffect.Config):
        speed: CoercedFloat = Field(
            1.5,
            description="Board widths a runner crosses a second at full volume",
            ge=0.5,
            le=5.0,
        )
        kick_color: Color = Field(
            "#FF2000", description="Color of the kick, along the front row"
        )
        snare_color: Color = Field(
            "#FFD000", description="Color of the snare, along a middle row"
        )
        hat_color: Color = Field(
            "#00C0FF", description="Color of the hats, along the top row of keys"
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        board = keyboard_layout(pixel_count)
        self._x: FloatArray = board.x
        rows, count = keyboard_rows(board)
        # Row 0 is the light bar; on a plain strip, every lane is the one row there is
        rows_for = (count - 1, count // 2, min(1, count - 1))
        self._lane_of: IntArray = np.full(pixel_count, -1)
        for lane, row in enumerate(rows_for):
            self._lane_of[rows == row] = lane
        self._one_row = count == 1
        # Each runner: its lane and how far across the board it is
        self.runners: FloatArray = np.zeros((0, 2))
        self._drums = DrumLatch()

    @override
    def config_updated(self, config: object) -> None:
        self._colors = np.array(
            [
                color_array(color)
                for color in (
                    self.config.kick_color,
                    self.config.snare_color,
                    self.config.hat_color,
                )
            ]
        )

    @override
    def audio_data_updated(self, data: AudioAnalysisSource) -> None:
        super().audio_data_updated(data)
        self._drums.listen(data)

    @override
    def render(self) -> None:
        dt = self.step()
        # Each drum sends a runner across its own row of keys
        for drum in self._drums.take():
            runner = np.array([[LANES[drum], -0.02]])
            self.runners = np.concatenate((self.runners, runner))[-MAX_RUNNERS:]
        if len(self.runners):
            speed = self.config.speed * (0.6 + self.loudness)
            self.runners[:, 1] += dt * speed
            self.runners = self.runners[self.runners[:, 1] < 1 + TAIL]
        lane_of = self._lane_of
        # The lanes glow faintly with the volume
        in_lane = lane_of >= 0
        pixels = (
            self._colors[np.maximum(lane_of, 0)]
            * np.where(in_lane, 0.03 + 0.07 * self.loudness, 0.0)[:, None]
        )
        for lane, place in self.runners:
            on = (lane_of == lane) | self._one_row
            behind = place - self._x
            level = np.where(
                on & (behind > -0.03) & (behind < TAIL),
                1 - np.clip(behind, 0, TAIL) / TAIL,
                0.0,
            )
            color = self._colors[int(lane)]
            np.maximum(pixels, color * (level**1.5)[:, None], out=pixels)
        self.pixels = pixels
