from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import CorsairEffect, desk_layout
from ledfx.effects.utils.custom import FloatArray, hue_colors


class DeskRainbow(CorsairEffect):
    NAME = "Desk Rainbow"

    class Config(CorsairEffect.Config):
        repeats: CoercedFloat = Field(
            1.0, description="Rainbows across the desk", ge=0.25, le=4.0
        )
        speed: CoercedFloat = Field(
            0.25,
            description="Rainbows flowing past per beat of the song",
            ge=0.0,
            le=2.0,
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        self._x: FloatArray = desk_layout(pixel_count).x
        self.shift = 0.0

    @override
    def render(self) -> None:
        self.shift += self.song_moved() * self.config.speed + self.step() * 0.03
        # One rainbow across the whole desk, flowing from the keyboard towards the PC
        hues = (self._x * self.config.repeats - self.shift) % 1
        self.pixels = hue_colors(hues) * (0.5 + 0.5 * self.loudness)
