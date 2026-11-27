"""What the Room effects that cut the room into sections share.

A SectionsEffect cuts the room (the desk's devices and the wall, each LED at its place in
it) into sections: slices from the keyboard to the PC, or along the chain of devices, or whole
devices. Their edges can sit still, jump or glide to new places every few bars, so the sections
change place and width. It hears the music in bands and tells a hit from a loud passage (how
easily is the sensitivity; which band, reacts_to), and it flashes sections or any LEDs: a flash
is cut dead or faded out, and leaves the LEDs dark for a pause before they can flash again.
The flash of each LED is kept for itself, so a flash stays where it began when the sections
move around it.

An effect built on it picks the settings it needs from the mixins below (Config is made of
them) and draws in draw(): cut() first, then whatever it does with the sections and the music.
The helpers need the settings of the mixin they come from: listen() and main_hit() those of
HitConfig, flash() and flashes() those of FlashConfig, choose() PatternConfig, cut() a
LayoutConfig and a CutConfig.
"""

from typing import Literal, NamedTuple

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects import Effect
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect

# How the room is cut into sections, how they move, and which of them flash on each hit
Layout = Literal["Across", "Chain", "Devices", "Mixed"]
Move = Literal["Never", "Jump", "Slide"]
Pattern = Literal["Alternate", "Chase", "Random"]
# Which part of the music sets off the flashes
Reacts = Literal["All", "Bass", "Mids", "Highs"]
BANDS = {"Bass": LOWS, "Mids": MIDS, "Highs": HIGHS}
# The cuts Mixed goes through, one for each move
LAYOUTS = ("Across", "Chain", "Devices")

# A hit is a band that rises this far over its own recent level (followed at this rate a
# second): from the first number when the sensitivity is 0 down to the second when it is 1
BASE_FOLLOW = 4.0
LEAST_SENSITIVE = 0.55
MOST_SENSITIVE = 0.08
# A quiet moment is not flashed at, up to this level of the music when the sensitivity is 0
QUIET = 0.35
# Seconds between two hits that set off flashes
MIN_GAP = 0.09
# The treble's own quick flashes last this share of a flash, and the treble must rise this
# much further than the rest to set one off
SPARK_LENGTH = 0.45
SPARK_HARDER = 1.1
# Seconds a flash takes to fade out when the fade is all the way up
FADE_TIME = 0.6
# Each bar of music the colors slide this far along the gradient
BAR_STEP = 0.19
# A flash opens white for this share of its length, this white
ONSET = 0.25
ONSET_WHITE = 0.35
# Beats in a bar
BAR = 4
# When the sections move they are no longer all the same width: each is between these
# shares of an equal one
WIDTH = (0.4, 1.6)
# A slide takes this share of the time between two moves, the rest is spent at rest
SLIDE = 0.6


class LayoutConfig(RoomEffect.Config):
    layout: Layout = Field(
        "Across",
        description="How the room is cut: Across (slices from the keyboard to the PC, the "
        "wall above the PC cut with it), Chain (along the chain of devices, the wall last), "
        "Devices (whole devices, never cut) or Mixed (each of these in turn, one every "
        "move)",
    )


class CutConfig(LayoutConfig):
    sections: CoercedInt = Field(
        4, description="How many sections the room is cut into", ge=2, le=12
    )


class MovingCutConfig(CutConfig):
    move: Move = Field(
        "Jump",
        description="How the sections change place: Never, Jump (their edges jump to new "
        "places) or Slide (their edges glide there)",
    )
    move_every: CoercedInt = Field(
        2,
        description="Bars of music between two moves of the sections",
        ge=1,
        le=16,
    )


class SensitivityConfig(RoomEffect.Config):
    sensitivity: CoercedFloat = Field(
        0.6,
        description="How easily the music sets off a flash: low waits for a hard hit, high "
        "flashes on soft ones",
        ge=0.0,
        le=1.0,
    )


class HitConfig(SensitivityConfig):
    reacts_to: Reacts = Field(
        "All",
        description="Which part of the music sets off the flashes: Bass (the kick and the "
        "low notes), Mids, Highs, or All (the bass and the mids, the treble adding quick "
        "flashes of its own)",
    )


class FlashConfig(RoomEffect.Config):
    flash_length: CoercedFloat = Field(
        0.15,
        description="How long each flash stays on, in seconds",
        ge=0.03,
        le=0.8,
    )
    fade: CoercedFloat = Field(
        0.0,
        description="0 cuts each flash dead, 1 lets it fade out smoothly",
        ge=0.0,
        le=1.0,
    )
    pause: CoercedFloat = Field(
        0.05,
        description="The dark pause a section keeps after a flash, in seconds",
        ge=0.0,
        le=0.4,
    )


class PatternConfig(RoomEffect.Config):
    pattern: Pattern = Field(
        "Alternate",
        description="Which sections flash on each hit: Alternate (every other one, then the "
        "others), Chase (one after another) or Random",
    )


class Heard(NamedTuple):
    """What the music is doing this frame."""

    # How far each band is over its own recent level
    rise: FloatArray
    # The rise that counts as a hit
    threshold: float
    # How loud what the effect reacts to is, 0 to 1
    level: float
    # Loud enough to flash at all
    loud: bool
    # The band the effect reacts to, None for all of the music
    band: int | None


@Effect.no_registration
class SectionsEffect(RoomEffect):
    """The room cut into sections, the music heard in bands and flashes kept for each LED."""

    class Config(MovingCutConfig, PatternConfig, HitConfig, FlashConfig):
        pass

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        # Where each LED is along each way of cutting the room, 0 to 1
        span = float(np.ptp(self.x)) or 1.0
        # (the devices may have been moved: the lowest LED is not always on the desk, nor
        # the highest on the wall; a strip with no height is all at the top, as it always was)
        bottom = float(self.y.min())
        height = float(np.ptp(self.y))
        up = (self.y - bottom) / height if height > 0 else np.ones(self.size)
        self._places = {
            "Across": (self.x - self.x.min()) / span,
            "Chain": self.path,
            "Devices": self.stage / max(int(self.stage.max()), 1),
            "Up": up,
        }
        self._cut_for = 0
        self._epoch: int | None = None
        self._count = 0
        self._edges = np.zeros(0)
        self._edges_to = self._edges
        self._edges_from = self._edges
        self._section = np.zeros(self.size, dtype=int)
        self._layout = "Across"
        self._place = self._places["Across"]
        # How far through its section each LED is, 0 to 1
        self._local = np.zeros(self.size)
        # How recent the music has been, to tell a hit from a loud passage
        self._base = np.zeros(3)
        self._since = 9.0
        self._turn = 0
        # Per LED, so that a flash stays where it began when the sections move: the seconds
        # since its flash began, how long it lasts and how long before it may flash again,
        # its color and how bright
        self._age = np.full(self.size, 99.0)
        self._length = np.full(self.size, 0.1)
        self._done = np.full(self.size, 0.1)
        self._color = np.zeros((self.size, 3))
        self._gain = np.zeros(self.size)
        # Flashes set to begin a moment from now: [seconds to go, sections, length, shift,
        # level, places]
        self._queue: list[list] = []
        self.setup()

    def setup(self) -> None:
        """Set up what the effect needs of its own; the sections' geometry is ready."""

    # ---- the sections ----------------------------------------------------------------

    @staticmethod
    def _equal(count: int) -> FloatArray:
        """The edges between equal sections: where each but the first begins."""
        return np.arange(1, count) / count

    def _partition(self, count: int) -> FloatArray:
        """Edges that cut the room into sections of different widths."""
        widths = self._rng.uniform(*WIDTH, count)
        return np.cumsum(widths)[:-1] / widths.sum()

    def section_count(self) -> int:
        """How many sections the room is cut into now."""
        return int(self.config.sections)

    def edges_now(self, count: int, epoch: int) -> FloatArray:
        """The edges between the sections (where each but the first begins, 0 to 1) in this
        move (epoch): moved every few bars in one go or gliding, as move says."""
        config = self.config
        move = getattr(config, "move", "Never")
        if self._cut_for != count:
            self._cut_for = count
            self._epoch = None
            self._edges = self._equal(count)
            self._edges_to = self._edges
            self._edges_from = self._edges
        if self._epoch is None:
            self._epoch = epoch
        elif epoch != self._epoch:
            self._epoch = epoch
            self._edges_from = self._edges
            self._edges_to = (
                self._equal(count) if move == "Never" else self._partition(count)
            )
        if move == "Slide":
            # Gliding to the new edges over the first part of the time between two moves
            span = self.span()
            done = np.clip((self.cycle - epoch * span) / span / SLIDE, 0.0, 1.0)
            done = done * done * (3 - 2 * done)
            self._edges = self._edges_from + (self._edges_to - self._edges_from) * done
        else:
            self._edges = self._edges_to
        return self._edges

    def span(self) -> int:
        """Beats between two moves of the sections."""
        return BAR * int(getattr(self.config, "move_every", 2))

    def cut(self) -> None:
        """Where the sections are this frame: the section each LED is in (_section), how far
        through it the LED is (_local), and how many sections there are (_count)."""
        config = self.config
        count = self.section_count()
        epoch = int(self.cycle // self.span())
        edges = self.edges_now(count, epoch)
        layout = (
            LAYOUTS[epoch % len(LAYOUTS)] if config.layout == "Mixed" else config.layout
        )
        place = self._places[layout]
        section = np.searchsorted(edges, place, side="right")
        low = np.concatenate(([0.0], edges))[section]
        high = np.concatenate((edges, [1.0]))[section]
        self._count = count
        self._layout = layout
        self._section = section
        self._place = place
        self._local = (place - low) / np.maximum(high - low, 1e-9)

    def colors(self, shift: float = 0.0) -> FloatArray:
        """One color of the gradient for each section, spread along it and sliding a step
        every bar of music."""
        count = self._count
        bar = self.beat_number // BAR
        place = (np.arange(count) + 0.5) / count + bar * BAR_STEP + shift
        return self.color(place % 1)

    # ---- the music -------------------------------------------------------------------

    def listen(self, dt: float) -> Heard:
        """Hear the music for this frame (call it once, every frame)."""
        config = self.config
        real = dt / self.pace
        rise = self.levels - self._base
        self._base += (self.levels - self._base) * min(1.0, real * BASE_FOLLOW)
        sensitivity = config.sensitivity
        threshold = LEAST_SENSITIVE - (LEAST_SENSITIVE - MOST_SENSITIVE) * sensitivity
        # The part of the music the flashes react to: one band, or all of it
        band = BANDS.get(getattr(config, "reacts_to", "All"))
        level = float(self.levels.max() if band is None else self.levels[band])
        self._since += dt
        return Heard(rise, threshold, level, level >= QUIET * (1 - sensitivity), band)

    def main_hit(self, heard: Heard) -> bool:
        """Whether the music has just been struck, in the part of it asked for (the bass
        also by the kick), and not too soon after the last hit."""
        if not heard.loud:
            return False
        rise, band = heard.rise, heard.band
        if band is None:
            hit = self.on_beat or max(rise[LOWS], rise[MIDS]) > heard.threshold
        elif band == LOWS:
            # The kick is the bass
            hit = self.on_beat or rise[LOWS] > heard.threshold
        else:
            hit = rise[band] > heard.threshold
        if hit and self._since >= MIN_GAP:
            self._since = 0.0
            return True
        return False

    @staticmethod
    def spark_hit(heard: Heard) -> bool:
        """Whether the treble has just been struck hard, when all of the music counts."""
        return (
            heard.loud
            and heard.band is None
            and heard.rise[HIGHS] > heard.threshold * SPARK_HARDER
        )

    def choose(self) -> np.ndarray:
        """The sections this hit is for, as the pattern says."""
        count = self._count
        which = np.arange(count)
        pattern = self.config.pattern
        if pattern == "Alternate":
            chosen = which % 2 == self._turn % 2
        elif pattern == "Chase":
            chosen = which == self._turn % count
        else:
            chosen = np.zeros(count, dtype=bool)
            chosen[self._rng.choice(count, max(count // 2, 1), replace=False)] = True
        self._turn += 1
        return chosen

    # ---- the flashes -----------------------------------------------------------------

    def resting(self) -> np.ndarray:
        """The LEDs that have rested since their last flash and may flash again."""
        return self._age >= self._done + self.config.pause

    def flash_leds(
        self, leds: np.ndarray, colors: FloatArray, length: float, level: float
    ) -> None:
        """Set the given LEDs flashing (those not resting are left to finish), in the
        color or colors given, as bright as the level of the music."""
        leds = leds & self.resting()
        if not leds.any():
            return
        self._color[leds] = colors[leds] if colors.ndim == 2 else colors
        self._gain[leds] = 0.7 + 0.3 * level
        self._age[leds] = 0.0
        self._length[leds] = length
        self._done[leds] = length + self.config.fade * FADE_TIME

    def flash(
        self,
        chosen: np.ndarray,
        length: float,
        shift: float,
        level: float,
        of: np.ndarray | None = None,
        places: FloatArray | None = None,
    ) -> None:
        """Set the chosen sections flashing, each in its color of the gradient, those that
        have rested enough since their last flash. `of` says which cell each LED is in when
        the cells are not the sections, `places` where each cell's color is on the gradient
        (0 to 1) when it is not spread along it."""
        of = self._section if of is None else of
        cells = len(chosen)
        # A cell may flash when all its LEDs have rested
        busy = np.bincount(of, weights=(~self.resting()).astype(float), minlength=cells)
        chosen = chosen & (busy == 0)
        if not chosen.any():
            return
        if places is None:
            bar = self.beat_number // BAR
            places = (np.arange(cells) + 0.5) / cells + bar * BAR_STEP
        colors = self.color((places + shift) % 1)
        leds = chosen[of]
        self._color[leds] = colors[of[leds]]
        self._gain[leds] = 0.7 + 0.3 * level
        self._age[leds] = 0.0
        self._length[leds] = length
        self._done[leds] = length + self.config.fade * FADE_TIME

    def schedule(
        self,
        delay: float,
        chosen: np.ndarray,
        length: float,
        shift: float,
        level: float,
        places: FloatArray | None = None,
    ) -> None:
        """Flash the chosen sections a moment from now."""
        self._queue.append([delay, chosen, length, shift, level, places])

    def run_queue(self, dt: float) -> None:
        """Start the flashes that are due."""
        waiting = []
        for entry in self._queue:
            entry[0] -= dt
            if entry[0] <= 0:
                _, chosen, length, shift, level, places = entry
                self.flash(chosen, length, shift, level, places=places)
            else:
                waiting.append(entry)
        self._queue = waiting

    def flashes(self, dt: float) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Move the flashes on: the color of each LED (n, 3), how white it opens (0 to 1) and
        how lit it is (0 to 1). Each flash is on for its length, then cut dead or faded
        out."""
        self._age += dt
        over = self._age - self._length
        tail = FADE_TIME * self.config.fade
        fading = np.clip(1 - over / max(tail, 1e-9), 0.0, 1.0) ** 2 if tail > 0 else 0.0
        level = np.where(over < 0, 1.0, fading) * self._gain
        opening = np.clip(1 - self._age / (ONSET * self._length), 0.0, 1.0) * (over < 0)
        return self._color * level[:, None], opening, level
