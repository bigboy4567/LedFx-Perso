"""Sound-reactive moves the Corsair devices share.

Each move is one idea (a kick ducking the light, heat building up with the
music, a gate on the tempo...) drawn on the shape of a device: an effect names
its device with KIND, and the move reads where each LED sits from that device's
Shape.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar, Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt, Color
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects import Effect
from ledfx.effects.audio import AudioAnalysisSource
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import (
    HIGHS,
    LOWS,
    MIDS,
    CorsairEffect,
    DrumLatch,
    aio_layout,
    fan_layout,
    fan_xy,
    keyboard_layout,
    keyboard_rows,
    mat_height,
    mat_layout,
    ram_layout,
    stack_height,
)
from ledfx.effects.utils.custom import (
    HAT,
    KICK,
    SNARE,
    FloatArray,
    IntArray,
    color_array,
    heat_colors,
)

Kind = Literal["keyboard", "mat", "fans", "aio", "ram"]
WHITE = np.array((255.0, 255.0, 255.0))


@dataclass(frozen=True)
class Shape:
    """Where each LED of a device sits, as the moves see it.

    x runs left to right and y from the bottom to the top, both 0 to 1. The parts
    (a row of keys, a fan, a stick...) are numbered in the order a move travels
    through them. Each LED answers to one band: LOWS, MIDS or HIGHS. Beams run
    along travel, 0 to 1, each in one of the lanes; a filling covers the LEDs in
    the order of fill; angle is an LED's place round its ring, 0 to 1.
    """

    x: FloatArray
    y: FloatArray
    part: IntArray
    parts: int
    band: IntArray
    travel: FloatArray
    lane: IntArray
    lanes: int
    fill: FloatArray
    angle: FloatArray


def _numbered(values: IntArray) -> tuple[IntArray, int]:
    """The values renumbered 0, 1, 2... in order, and how many different ones there are."""
    kinds, numbers = np.unique(values, return_inverse=True)
    return numbers.astype(int).reshape(-1), int(kinds.size)


def _spread_bands(part: IntArray, parts: int) -> IntArray:
    """The bands spread over the parts: LOWS for the first, HIGHS for the last."""
    return np.rint(part * HIGHS / max(parts - 1, 1)).astype(int)


def _keyboard(pixel_count: int) -> Shape:
    board = keyboard_layout(pixel_count)
    rows, count = keyboard_rows(board)
    # Rows from the front of the board to the light bar at the back; the bass on the left
    part = count - 1 - rows
    bands = np.minimum((board.x * 3).astype(int), HIGHS)
    return Shape(
        board.x, 1 - board.y, part, count, bands, board.x, part, count, board.x, board.x
    )


def _mat(pixel_count: int) -> Shape:
    mat = mat_layout(pixel_count)
    height = mat_height(mat)
    # The mouse first, then the pad from the bottom of its U up to the tips
    part, parts = _numbered(
        np.where(mat.mouse, 0, 1 + np.minimum((height * 3).astype(int), 2))
    )
    bands = np.where(
        mat.mouse | (np.abs(mat.along - 0.5) < 0.1),
        MIDS,
        np.where(mat.along < 0.5, LOWS, HIGHS),
    )
    one_lane = np.zeros(pixel_count, dtype=int)
    return Shape(
        mat.along, height, part, parts, bands, mat.along, one_lane, 1, height, mat.along
    )


def _fans(pixel_count: int) -> Shape:
    fans = fan_layout(pixel_count)
    across, _ = fan_xy(fans)
    height = stack_height(fans)
    # The bottom fan first, with the bass; beams rise up the left or the right of the stack
    part = fans.count - 1 - fans.fan
    side = (across > 0).astype(int)
    return Shape(
        (across + 1) / 2,
        height,
        part,
        fans.count,
        _spread_bands(part, fans.count),
        height,
        side,
        2,
        height,
        fans.angle,
    )


def _aio(pixel_count: int) -> Shape:
    aio = aio_layout(pixel_count)
    # The pump's ring first, with the bass, then each radiator fan
    ring, rings = _numbered(np.where(aio.pump, -1, aio.fan))
    turn = 2 * np.pi * aio.angle
    return Shape(
        0.5 + 0.5 * np.sin(turn),
        0.5 + 0.5 * np.cos(turn),
        ring,
        rings,
        np.minimum(ring, HIGHS),
        aio.angle,
        ring,
        rings,
        (ring + aio.angle) / rings,
        aio.angle,
    )


def _ram(pixel_count: int) -> Shape:
    ram = ram_layout(pixel_count)
    across = (ram.stick + 0.5) / ram.sticks
    return Shape(
        across,
        ram.height,
        ram.stick,
        ram.sticks,
        _spread_bands(ram.stick, ram.sticks),
        ram.height,
        ram.stick,
        ram.sticks,
        ram.height,
        across,
    )


SHAPES: dict[Kind, Callable[[int], Shape]] = {
    "keyboard": _keyboard,
    "mat": _mat,
    "fans": _fans,
    "aio": _aio,
    "ram": _ram,
}


def device_shape(kind: Kind, pixel_count: int) -> Shape:
    return SHAPES[kind](pixel_count)


@Effect.no_registration
class ShapedEffect(CorsairEffect):
    """A Corsair effect drawn on the shape of the device its KIND names."""

    KIND: ClassVar[Kind]

    def on_activate(self, pixel_count: int) -> None:
        self.shape = device_shape(self.KIND, pixel_count)
        self.begin(pixel_count)

    def begin(self, pixel_count: int) -> None:
        """Set up the move's own state, once the shape is known."""


@Effect.no_registration
class SidechainMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        depth: CoercedFloat = Field(
            0.9, description="How far each kick ducks the light", ge=0.2, le=1.0
        )
        release: CoercedFloat = Field(
            0.6,
            description="Beats of the song for the light to swell back after a kick",
            ge=0.1,
            le=2.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._ducked = 0.0
        self._shift = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        self._shift += self.song_moved() * 0.03
        if self.beat():
            self._ducked = 1.0
        release = self.config.release * self.song.beat_length()
        self._ducked = max(0.0, self._ducked - dt / release)
        # Like a pad sidechained to the kick: it drops away, then swells back
        swell = 1 - self.config.depth * self._ducked**2
        colors = self.get_gradient_color_vectorized1d(
            (self.shape.x * 0.8 + self._shift) % 1
        )
        self.pixels = colors * swell * (0.15 + 0.85 * self.loudness)


@Effect.no_registration
class ThermalMove(ShapedEffect):
    class Config(CorsairEffect.Config):
        cooling: CoercedFloat = Field(
            1.2, description="How quickly the heat fades away", ge=0.2, le=4.0
        )
        sensitivity: CoercedFloat = Field(
            1.0, description="How quickly the music heats the LEDs", ge=0.2, le=4.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._heat: FloatArray = np.zeros(pixel_count)
        # Some LEDs catch the heat a little faster than others, so it builds in patches
        self._catch: FloatArray = 0.6 + 0.8 * self._rng.random(pixel_count)

    @override
    def render(self) -> None:
        dt = self.step()
        band = self.shape.band
        # Each LED warms with its own band, and every kick heats the bass LEDs
        warming = self.levels[band] ** 2 * self.config.sensitivity * dt
        if self.beat():
            warming = warming + np.where(band == LOWS, 0.15, 0.0)
        self._heat += warming * self._catch
        # Hotter LEDs lose their heat faster, so only the loudest parts burn white
        self._heat -= dt * self.config.cooling * self._heat
        np.clip(self._heat, 0, 1, out=self._heat)
        self.pixels = heat_colors(self._heat)


# The longest gate pattern: a bar of four beats, four steps a beat
GATE_STEPS = 16


@Effect.no_registration
class GateMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        steps_per_beat: CoercedInt = Field(
            4, description="Steps of the gate in each beat of the song", ge=1, le=4
        )
        open_share: CoercedFloat = Field(
            0.6,
            description="How much of an open step the light stays on",
            ge=0.2,
            le=0.95,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._counted = 0.0
        self._bar = 0
        self._pattern = self._new_pattern()

    def _new_pattern(self) -> np.ndarray:
        pattern = self._rng.random(GATE_STEPS) < 0.55
        pattern[0] = True
        return pattern

    @override
    def render(self) -> None:
        per_beat = self.config.steps_per_beat
        moved = self.song_moved()
        self._counted += moved
        # Without a tempo to follow, each hit moves the gate on a step
        if moved == 0 and self.hit():
            self._counted += 1 / per_beat
        bar = int(self._counted // 4)
        if bar != self._bar:
            self._bar = bar
            self._pattern = self._new_pattern()
        steps = self._counted * per_beat
        within = steps % 1
        # The pattern ripples through the parts, a step later in each
        which = (int(steps) - self.shape.part) % (4 * per_beat)
        open_ = self._pattern[which] & (within < self.config.open_share)
        level = np.where(open_, 0.05 + 0.95 * self.loudness, 0.02)
        colors = self.get_gradient_color_vectorized1d(
            (self.shape.part / max(self.shape.parts, 1) + bar * 0.17) % 1
        )
        self.pixels = colors * level[:, None]


@Effect.no_registration
class ShimmerMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        sparkle: CoercedFloat = Field(
            1.0,
            description="How much the treble sets the LEDs sparkling",
            ge=0.2,
            le=4.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._twinkle: FloatArray = np.zeros(pixel_count)
        self._glow = 0.0
        self._tint = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        size = self._twinkle.size
        self._twinkle *= float(np.exp(-dt * 7))
        # The treble sparkles over a glow that swells with the bass
        chance = self.levels[HIGHS] ** 2 * self.config.sparkle * dt * 6
        self._twinkle[self._rng.random(size) < chance] = 1.0
        self._glow += (self.levels[LOWS] * 0.6 - self._glow) * min(1.0, dt * 6)
        # The colors follow the note being played
        if self.heard is not None:
            self._tint = self.heard / 12 % 1
        colors = self.get_gradient_color_vectorized1d(
            (self.shape.x * 0.5 + self._tint) % 1
        )
        pixels = colors * (0.05 + self._glow)
        pixels = pixels + (WHITE - pixels) * (self._twinkle**2)[:, None]
        self.pixels = np.clip(pixels, 0, 255)


@Effect.no_registration
class QuakeMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        strength: CoercedFloat = Field(
            1.0, description="How hard the bass shakes the light", ge=0.2, le=2.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._shake = 0.0
        self._cracks: FloatArray = np.zeros(pixel_count)

    @override
    def render(self) -> None:
        dt = self.step()
        size = self._cracks.size
        strength = self.config.strength
        self._shake = max(
            self._shake * float(np.exp(-dt * 6)),
            self.levels[LOWS] ** 3 * 0.6 * strength,
        )
        self._cracks *= float(np.exp(-dt * 8))
        # Each kick is a jolt that cracks the light open in places
        if self.beat():
            self._shake = max(self._shake, strength)
            self._cracks[self._rng.random(size) < 0.15] = 1.0
        shake = min(self._shake, 1.0)
        offset = float(self._rng.normal()) * shake * 0.15
        jitter = 1 - shake * 0.7 * self._rng.random(size)
        colors = self.get_gradient_color_vectorized1d((self.shape.y * 0.6 + offset) % 1)
        pixels = colors * (jitter * (0.1 + 0.9 * self.loudness))[:, None]
        pixels = pixels + (WHITE - pixels) * (self._cracks**2)[:, None]
        self.pixels = np.clip(pixels, 0, 255)


@Effect.no_registration
class LiquidMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        slosh: CoercedFloat = Field(
            1.0, description="How much each kick sloshes the liquid", ge=0.0, le=3.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._level = 0.0
        self._rise = 0.0
        self._tilt = 0.0
        self._lean = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        # The volume fills it, and the balance of bass and treble tips it over
        lows, _, highs = self.levels
        self._rise += (0.05 + 0.85 * self.loudness - self._level) * 30 * dt
        self._lean += ((lows - highs) * 0.6 - self._tilt) * 30 * dt
        if self.beat():
            self._rise += 0.6 * self.config.slosh
            self._lean += float(self._rng.choice((-1.0, 1.0))) * 0.8 * self.config.slosh
        damping = float(np.exp(-dt * 3))
        self._rise *= damping
        self._lean *= damping
        self._level += self._rise * dt
        self._tilt += self._lean * dt
        shape = self.shape
        depth = self._level + self._tilt * (shape.x - 0.5) - shape.y
        # Under the surface it glows, and the surface itself shines
        level = np.where(depth >= 0, 0.55, 0.02) + 0.45 * np.exp(-((depth / 0.07) ** 2))
        colors = self.get_gradient_color_vectorized1d(np.clip(shape.y, 0, 1) * 0.9)
        self.pixels = np.clip(colors * level[:, None], 0, 255)


@Effect.no_registration
class OverloadMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        charge_speed: CoercedFloat = Field(
            1.0, description="How quickly the bass charges it up", ge=0.2, le=4.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self.charge = 0.0
        self._flash = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        speed = self.config.charge_speed
        # The bass charges it up and it leaks a little; once full, it blows in a flash
        self.charge += (self.levels[LOWS] ** 2 * 0.25 * speed - 0.03) * dt
        if self.beat():
            self.charge += 0.05 * speed
        self.charge = max(0.0, self.charge)
        if self.charge >= 1:
            self.charge = 0.0
            self._flash = 1.0
        self._flash *= float(np.exp(-dt * 4))
        fill = self.shape.fill
        edge = np.exp(-(((fill - self.charge) / 0.04) ** 2)) * (self.charge > 0.01)
        level = np.where(fill <= self.charge, 0.45, 0.02) + 0.55 * edge
        # Nearly full, it starts to crackle
        if self.charge > 0.8:
            crackle = (self.charge - 0.8) / 0.2
            level = level * (1 - 0.5 * crackle * self._rng.random(fill.size))
        colors = self.get_gradient_color_vectorized1d(np.clip(fill, 0, 1) * 0.999)
        pixels = colors * level[:, None]
        self.pixels = np.clip(pixels + (WHITE - pixels) * self._flash, 0, 255)


# Echoes waiting their turn, at most
MAX_DUE = 64


@Effect.no_registration
class EchoMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        echoes: CoercedInt = Field(3, description="Echoes after each kick", ge=1, le=6)
        echo_gap: CoercedFloat = Field(
            0.5,
            description="Beats of the song from one echo to the next",
            ge=0.125,
            le=1.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        parts = self.shape.parts
        self.glow: FloatArray = np.zeros(parts)
        self._hues: FloatArray = np.zeros(parts)
        # Each echo still to come: when, on which part, how strong, and its color
        self._due: list[tuple[float, int, float, float]] = []
        self._hue = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        self.glow *= float(np.exp(-dt * 6))
        if self.beat():
            # Each kick flashes the first part, and its echoes fade away through the rest
            self._hue = (self._hue + 0.13) % 1
            echoes = self.config.echoes
            gap = self.config.echo_gap * self.song.beat_length()
            last = self.shape.parts - 1
            for echo in range(echoes + 1):
                part = round(echo * last / echoes)
                self._due.append((self.now + echo * gap, part, 0.65**echo, self._hue))
            self._due = self._due[-MAX_DUE:]
        waiting: list[tuple[float, int, float, float]] = []
        for at, part, strength, hue in self._due:
            if at > self.now:
                waiting.append((at, part, strength, hue))
            elif strength >= self.glow[part]:
                self.glow[part] = strength
                self._hues[part] = hue
        self._due = waiting
        part = self.shape.part
        colors = self.get_gradient_color_vectorized1d(self._hues[part])
        self.pixels = colors * self.glow[part][:, None]


# Beams at once, at most; a beam's tail, as a share of its run
MAX_BEAMS = 8
TAIL = 0.25


@Effect.no_registration
class LasersMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            2.5,
            description="Runs a beam crosses a second at full volume",
            ge=0.5,
            le=8.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        # Each beam: its lane, where it is, which way it goes, and its color
        self.beams: FloatArray = np.zeros((0, 4))
        self._towards = 1.0

    @override
    def render(self) -> None:
        dt = self.step()
        shape = self.shape
        # Each percussive hit fires beams down lanes, more of them the louder it is,
        # the other way from the last ones
        if self.hit():
            count = min(shape.lanes, 1 + int(self.loudness * 2.5))
            lanes = self._rng.choice(shape.lanes, count, replace=False)
            start = 0.0 if self._towards > 0 else 1.0
            beams = np.column_stack(
                (
                    lanes.astype(float),
                    np.full(count, start),
                    np.full(count, self._towards),
                    np.full(count, self._rng.random()),
                )
            )
            self.beams = np.concatenate((self.beams, beams))[-MAX_BEAMS:]
            self._towards = -self._towards
        if len(self.beams):
            speed = self.config.speed * (0.6 + self.loudness)
            self.beams[:, 1] += self.beams[:, 2] * dt * speed
            inside = (self.beams[:, 1] > -TAIL) & (self.beams[:, 1] < 1 + TAIL)
            self.beams = self.beams[inside]
        size = shape.travel.size
        # A faint glow of the treble where no beam is
        pixels = self.get_gradient_color_vectorized1d(shape.travel * 0.999) * (
            0.02 + 0.06 * self.levels[HIGHS]
        )
        for lane, place, towards, hue in self.beams:
            behind = (place - shape.travel) * towards
            level = np.where(
                (shape.lane == lane) & (behind > -0.03) & (behind < TAIL),
                1 - np.clip(behind, 0, TAIL) / TAIL,
                0.0,
            )
            color = self.get_gradient_color_vectorized1d(np.full(size, hue))
            np.maximum(pixels, color * (level**2)[:, None], out=pixels)
        self.pixels = pixels


# Shots at once, at most; a beam's width as it closes in
MAX_SHOTS = 4
BEAM = 0.05


@Effect.no_registration
class CrossfireMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            1.5,
            description="How quickly the two beams close in, crossings a second",
            ge=0.5,
            le=5.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        # Each shot: how far it has come (0 to 1 closing in, 1 to 2 bursting),
        # where its beams meet, and its color
        self.shots: FloatArray = np.zeros((0, 3))

    @override
    def render(self) -> None:
        dt = self.step()
        # Each kick fires a beam from each end; they meet nearer the quieter end
        if self.beat():
            lows, _, highs = self.levels
            meet = float(np.clip(0.5 + 0.35 * (highs - lows), 0.15, 0.85))
            shot = np.array([[0.0, meet, self._rng.random()]])
            self.shots = np.concatenate((self.shots, shot))[-MAX_SHOTS:]
        if len(self.shots):
            self.shots[:, 0] += dt * self.config.speed * (0.7 + 0.6 * self.loudness)
            self.shots = self.shots[self.shots[:, 0] < 2]
        travel = self.shape.travel
        pixels = np.zeros((travel.size, 3))
        for progress, meet, hue in self.shots:
            color = self.get_gradient_color_vectorized1d(np.full(travel.size, hue))
            if progress < 1:
                left = meet * progress
                right = 1 - (1 - meet) * progress
                level = np.exp(-(((travel - left) / BEAM) ** 2)) + np.exp(
                    -(((travel - right) / BEAM) ** 2)
                )
            else:
                # Where they meet, they burst
                age = progress - 1
                radius = BEAM + 0.3 * age
                level = np.exp(-(((travel - meet) / radius) ** 2)) * (1 - age)
                color = color + (WHITE - color) * (1 - age) ** 4
            np.maximum(pixels, color * np.clip(level, 0, 1)[:, None], out=pixels)
        self.pixels = np.clip(pixels, 0, 255)


@Effect.no_registration
class SpokesMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        most_spokes: CoercedInt = Field(
            6, description="Spokes when the music is at its loudest", ge=2, le=8
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self.spokes = 1.0
        self.turn = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        # The louder the music, the more spokes, and each kick kicks them round
        wanted = 1 + self.loudness * (self.config.most_spokes - 1)
        self.spokes += (wanted - self.spokes) * min(1.0, dt * 3)
        count = max(1, round(self.spokes))
        self.turn += dt * 0.25 * self.loudness
        if self.beat():
            self.turn += 0.5 / count
        around = (self.shape.angle - self.turn) * count
        gap = np.abs(around - np.round(around)) / count
        level = np.exp(-((gap / 0.05) ** 2)) * (0.05 + 0.95 * self.loudness)
        # Each spoke has its own color
        hues = np.round(around) % count / count
        colors = self.get_gradient_color_vectorized1d(hues * 0.999)
        self.pixels = colors * level[:, None]


@Effect.no_registration
class DrumsMove(ShapedEffect):
    class Config(CorsairEffect.Config):
        kick_color: Color = Field(
            "#FF2000", description="Color of the kick, on the bass LEDs"
        )
        snare_color: Color = Field(
            "#FFD000", description="Color of the snare, on the mids LEDs"
        )
        hat_color: Color = Field(
            "#00C0FF", description="Color of the hats, on the treble LEDs"
        )
        decay: CoercedFloat = Field(
            5.0, description="How quickly a drum fades after a hit", ge=1.0, le=15.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self.hits: FloatArray = np.zeros(3)
        self._drums = DrumLatch()
        self._hat_leds: FloatArray = np.ones(pixel_count)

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
        self.hits *= float(np.exp(-self.step() * self.config.decay))
        band = self.shape.band
        for drum in self._drums.take():
            self.hits[{KICK: LOWS, SNARE: MIDS, HAT: HIGHS}[drum]] = 1.0
            # The hats sparkle on half of their LEDs, a different half each time
            if drum == HAT:
                self._hat_leds = (self._rng.random(band.size) < 0.5).astype(float)
        level = self.hits[band] * np.where(band == HIGHS, self._hat_leds, 1.0)
        glow = 0.04 + 0.1 * self.loudness
        self.pixels = self._colors[band] * np.maximum(level, glow)[:, None]


@Effect.no_registration
class ThereminMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        glide: CoercedFloat = Field(
            8.0, description="How quickly the glow follows the note", ge=1.0, le=30.0
        )
        glow_width: CoercedFloat = Field(
            0.14,
            description="Width of the glow, as a share of the device",
            ge=0.03,
            le=0.4,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self.place = 0.5
        self._kick = 0.0
        self._trail: FloatArray = np.zeros(pixel_count)

    @override
    def render(self) -> None:
        dt = self.step()
        if self.heard is not None:
            # Low notes at one end and high ones at the other, over four octaves
            target = float(np.clip((self.heard - 36) / 48, 0, 1))
        else:
            # With no note to follow, the balance of bass and treble sets the place
            lows, mids, highs = self.levels
            total = lows + mids + highs
            target = float((0.5 * mids + highs) / total) if total > 0.05 else self.place
        self.place += (target - self.place) * min(1.0, dt * self.config.glide)
        self._trail *= float(np.exp(-dt * 2.0))
        # Each kick swells the glow
        self._kick *= float(np.exp(-dt * 6))
        if self.beat():
            self._kick = 1.0
        travel = self.shape.travel
        width = self.config.glow_width * (1 + 0.6 * self._kick)
        glow = np.exp(-(((travel - self.place) / width) ** 2))
        np.maximum(self._trail, glow * self.loudness, out=self._trail)
        colors = self.get_gradient_color_vectorized1d(np.clip(travel, 0, 1) * 0.999)
        self.pixels = colors * self._trail[:, None]


# A wipe's leading edge, as a share of the device
WIPE_EDGE = 0.15


@Effect.no_registration
class WipeMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        beats_per_wipe: CoercedFloat = Field(
            1.0,
            description="Beats of the song for a wipe to cross the device",
            ge=0.25,
            le=4.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._old = float(self._rng.random())
        self._new = self._old
        self._progress = 1.0

    @override
    def render(self) -> None:
        dt = self.step()
        # Each beat wipes a new color across the device, from one end to the other
        if self.beat():
            self._old = self._new
            self._new = (self._new + 0.17 + 0.1 * float(self._rng.random())) % 1
            self._progress = 0.0
        crossing = self.config.beats_per_wipe * self.song.beat_length()
        self._progress = min(1.5, self._progress + dt / crossing)
        travel = self.shape.travel
        front = self._progress * (1 + WIPE_EDGE)
        mix = np.clip((front - travel) / WIPE_EDGE, 0, 1)
        old = self.get_gradient_color_vectorized1d(np.full(travel.size, self._old))
        new = self.get_gradient_color_vectorized1d(np.full(travel.size, self._new))
        colors = old + (new - old) * mix[:, None]
        # The leading edge shines white while the wipe is crossing
        edge = np.exp(-(((travel - front + WIPE_EDGE / 2) / (WIPE_EDGE / 2)) ** 2))
        shine = edge * float(self._progress < 1) * self.loudness * 0.6
        pixels = colors * (0.05 + 0.95 * self.loudness)
        self.pixels = np.clip(pixels + (WHITE - pixels) * shine[:, None], 0, 255)


@Effect.no_registration
class MoireMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        waves: CoercedFloat = Field(
            3.0, description="Waves across the device", ge=1.0, le=8.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._slow = 0.0
        self._fast = 0.0
        self._tint = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        lows, _, highs = self.levels
        # Two waves cross: the bass drives one and the treble the other the opposite
        # way, so the pattern only moves while there is music
        self._slow += dt * lows * 1.2
        self._fast -= dt * highs * 2.0
        self._tint += self.song_moved() * 0.02
        shape = self.shape
        waves = self.config.waves
        first = np.cos(2 * np.pi * (shape.travel * waves - self._slow))
        second = np.cos(
            2 * np.pi * ((shape.travel * 1.3 + 0.35 * shape.y) * waves - self._fast)
        )
        level = ((first + second + 2) / 4) ** 2
        colors = self.get_gradient_color_vectorized1d(
            (shape.travel + 0.3 * shape.y + self._tint) % 1
        )
        self.pixels = colors * (level * (0.05 + 0.95 * self.loudness))[:, None]


@Effect.no_registration
class FlareMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        fade: CoercedFloat = Field(
            3.0, description="How quickly a flare dies away", ge=0.5, le=10.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        parts = self.shape.parts
        self.flare: FloatArray = np.zeros(parts)
        self._hues: FloatArray = np.zeros(parts)
        self._last = -1
        self._pulse = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        self.flare *= float(np.exp(-dt * self.config.fade))
        self._pulse *= float(np.exp(-dt * 5))
        if self.beat():
            self._pulse = 1.0
        if self.hit():
            # Each hit flares a part of the device, two when it is loud, never
            # the same one twice running
            candidates = [p for p in range(self.shape.parts) if p != self._last] or [0]
            count = min(len(candidates), 1 + int(self.loudness > 0.7))
            chosen = self._rng.choice(candidates, count, replace=False)
            self.flare[chosen] = 1.0
            self._hues[chosen] = self._rng.random(count)
            self._last = int(chosen[-1])
        part = self.shape.part
        level = self.flare[part]
        pixels = self.get_gradient_color_vectorized1d(self._hues[part]) * level[:, None]
        # A fresh flare burns white before it takes its color
        pixels = pixels + (WHITE - pixels) * (level**8 * 0.6)[:, None]
        glow = 0.03 + 0.07 * self.loudness + 0.25 * self._pulse * self.loudness
        base = (
            self.get_gradient_color_vectorized1d(
                np.clip(self.shape.travel, 0, 1) * 0.999
            )
            * glow
        )
        self.pixels = np.clip(np.maximum(base, pixels), 0, 255)


# Bands the folded equalizer splits the spectrum into
FOLD_BANDS = 16


@Effect.no_registration
class FoldMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        gain: CoercedFloat = Field(
            1.5, description="How brightly the music lights the bands", ge=0.5, le=5.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        # How far each LED is from the middle: the bass stands there, the treble at the edges
        self._away: FloatArray = np.abs(self.shape.x - 0.5) * 2
        self._column: IntArray = np.minimum(
            (self._away * FOLD_BANDS).astype(int), FOLD_BANDS - 1
        )
        self._bands: FloatArray = np.zeros(FOLD_BANDS)
        self._shown: FloatArray = np.zeros(FOLD_BANDS)

    @override
    def audio_data_updated(self, data: AudioAnalysisSource) -> None:
        super().audio_data_updated(data)
        bands = self.melbank(filtered=True, size=FOLD_BANDS)
        self._bands = np.clip(np.asarray(bands, dtype=float) * self.config.gain, 0, 1)

    @override
    def render(self) -> None:
        self._shown += (self._bands - self._shown) * min(1.0, self.step() * 15)
        # An equalizer folded in half: both sides stand as high as their band is loud,
        # and the silence between songs leaves it dark
        height = self._shown[self._column] * min(1.0, self.loudness * 3)
        up = height > 0.03
        lit = (self.shape.y <= height + 1e-9) & up
        cap = np.exp(-(((self.shape.y - height) / 0.07) ** 2)) * up
        level = np.where(lit, 0.55, 0.03) + 0.45 * cap
        colors = self.get_gradient_color_vectorized1d(self._away * 0.999)
        self.pixels = np.clip(colors * level[:, None], 0, 255)


@Effect.no_registration
class GrooveMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        waves: CoercedFloat = Field(
            1.5, description="Waves across the device", ge=0.5, le=4.0
        )
        punch: CoercedFloat = Field(
            0.6, description="How hard each kick hits", ge=0.0, le=1.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._groove = 0.0
        self._kick = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        self._groove += self.song_moved()
        self._kick *= float(np.exp(-dt * 7))
        if self.beat():
            self._kick = 1.0
        travel = self.shape.travel
        # A wave locked to the tempo: a crest crosses the device each beat
        phase = self._groove - travel * self.config.waves
        wave = (0.5 + 0.5 * np.cos(2 * np.pi * phase)) ** 2
        level = (
            wave * (0.05 + 0.95 * self.loudness) * (1 + self.config.punch * self._kick)
        )
        colors = self.get_gradient_color_vectorized1d(
            (travel * 0.6 + self._groove * 0.03) % 1
        )
        self.pixels = np.clip(colors * level[:, None], 0, 255)


@Effect.no_registration
class FlutterMove(ShapedEffect, GradientEffect):
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        flutter: CoercedFloat = Field(
            1.0, description="How fast the LEDs change", ge=0.2, le=4.0
        )

    config = TypedConfig(Config)

    @override
    def begin(self, pixel_count: int) -> None:
        self._level: FloatArray = self._rng.random(pixel_count)
        self._goal: FloatArray = self._rng.random(pixel_count)

    @override
    def render(self) -> None:
        dt = self.step()
        size = self._level.size
        # The treble speeds the flutter up: the LEDs pick new levels more often
        chance = (0.3 + 10 * self.levels[HIGHS]) * self.config.flutter * dt
        picked = self._rng.random(size) < chance
        self._goal[picked] = self._rng.random(int(np.count_nonzero(picked)))
        self._level += (self._goal - self._level) * min(1.0, dt * 12)
        # Each LED flutters as much as its own band is loud: the bass LEDs with the bass
        loud = 0.02 + 0.98 * self.levels[self.shape.band]
        colors = self.get_gradient_color_vectorized1d(
            (self.shape.travel + 0.4 * self.levels[LOWS]) % 1
        )
        self.pixels = colors * (self._level * loud)[:, None]
