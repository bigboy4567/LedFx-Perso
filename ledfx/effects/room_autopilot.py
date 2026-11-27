import importlib
import logging
import pkgutil
import typing
from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

import ledfx.effects
from ledfx.color import LEDFX_GRADIENTS
from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.audio import AudioAnalysisSource
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, mix_white
from ledfx.effects.utils.structure import (
    BUILD,
    CALM,
    CUT,
    DROP,
    GROOVE,
    PAUSE,
    PHASES,
    Structure,
)

_LOGGER = logging.getLogger(__name__)

# The effects the Autopilot plays are the other Room effects (it is one itself)
NOT_PLAYED = {"room_autopilot"}
AUTO = "Auto"
# Beats in a bar: what the Autopilot changes on, as soon as the music allows
BAR = 4
# An effect waits for the end of the bar to give way to the next, at most this long
MAX_WAIT = 3.0
# The drop flashes white over whatever follows it, fading this fast
FLASH = 0.9
FLASH_FADE = 8.0
# A few more gradients than LedFx's own, in the vivid colors of a club
EXTRA_GRADIENTS = {
    "Neon": "linear-gradient(90deg, rgb(0, 60, 255) 0%, rgb(120, 0, 255) 50%, rgb(255, 0, 170) 100%)",
    "Acid": "linear-gradient(90deg, rgb(255, 230, 0) 0%, rgb(120, 255, 0) 50%, rgb(0, 255, 200) 100%)",
    "Ice and fire": "linear-gradient(90deg, rgb(0, 200, 255) 0%, rgb(255, 255, 255) 50%, rgb(255, 60, 0) 100%)",
}
GRADIENTS = {**LEDFX_GRADIENTS, **EXTRA_GRADIENTS}
# Section counts that look good, tried in this order of fancy
SECTION_COUNTS = (3, 4, 5, 6, 8, 10)


def played_effects() -> dict[str, type[RoomEffect]]:
    """The Room effects the Autopilot can play, by name."""
    found: dict[str, type[RoomEffect]] = {}
    for module in sorted(
        pkgutil.iter_modules(ledfx.effects.__path__), key=lambda found: found.name
    ):
        if not module.name.startswith("room_") or module.name in NOT_PLAYED:
            continue
        loaded = importlib.import_module(f"ledfx.effects.{module.name}")
        for item in vars(loaded).values():
            if (
                isinstance(item, type)
                and issubclass(item, RoomEffect)
                and item.__module__ == loaded.__name__
                and item.NAME
            ):
                found[item.NAME] = item
    return found


EFFECTS = played_effects()
Choice = Literal[(AUTO, *sorted(EFFECTS))]  # type: ignore[valid-type]

# What each phase of the song plays when left to the Autopilot, in an order that changes
# every time: gentle things for the quiet, meters for a breakdown, climbs for a build-up,
# sharp flashes for a drop, and the whole show for the groove
AUTO_POOLS: dict[int, tuple[str, ...]] = {
    CALM: (
        "Room Chromatic",
        "Room Swatches",
        "Room Pointer",
        "Room Beat Repeat",
        "Room Spectrum Blocks",
    ),
    PAUSE: (
        "Room Level Blocks",
        "Room Spectrum Blocks",
        "Room Cutouts",
        "Room Subdivide",
        "Room Pointer",
    ),
    BUILD: ("Room Build Drop", "Room Fuse", "Room Loading", "Room Staircase"),
    DROP: (
        "Room Strobe Zones",
        "Room Shards",
        "Room Lasers",
        "Room Glitch",
        "Room Sections",
        "Room Beacons",
    ),
    GROOVE: (
        "Room Sequencer",
        "Room Sections",
        "Room Disco",
        "Room Bounce",
        "Room Marquee",
        "Room Mosaic",
        "Room Shuffle",
        "Room Tunnel",
        "Room Meteors",
        "Room Mirror Sections",
        "Room Panels",
        "Room Cascade",
        "Room Duel",
        "Room Accordion",
    ),
}
# The setting that names what each phase plays
CHOSEN = {
    CALM: "calm_effect",
    GROOVE: "groove_effect",
    PAUSE: "pause_effect",
    BUILD: "build_effect",
    DROP: "drop_effect",
}


def limits(field: typing.Any, low: int, high: int) -> tuple[int, int]:
    """The bounds a number setting allows (ge and le), or the given ones."""
    for item in field.metadata:
        low = int(getattr(item, "ge", low))
        high = int(getattr(item, "le", high))
    return low, high


def new_cut(effect: type[RoomEffect], rng: np.random.Generator) -> dict[str, object]:
    """Settings that cut the room another way, for an effect cut into sections: how many,
    along what, and how they move."""
    fields = effect.config_model().model_fields
    settings: dict[str, object] = {}
    if "sections" in fields:
        low, high = limits(fields["sections"], 2, 12)
        counts = [n for n in SECTION_COUNTS if low <= n <= high]
        if counts:
            settings["sections"] = int(rng.choice(counts))
    for name, skip in (("layout", ()), ("move", ("Never",))):
        if name in fields:
            options = [
                item
                for item in typing.get_args(fields[name].annotation)
                if item not in skip
            ]
            if options:
                settings[name] = str(rng.choice(options))
    return settings


class RoomAutopilot(RoomEffect):
    """A VJ that follows the song. It hears what the song is doing (quiet, in its groove,
    in a breakdown with the bass gone, building up to a drop, in the gap just before it,
    or in the drop itself) and changes what the room shows by itself, at the end of the bar,
    each time the song changes: an effect for each phase, a new gradient and a new way of
    cutting the room at every change, and a change now and then inside a long groove. Each
    phase can be given an effect of its own, or left on Auto to be played from a set that
    suits it. The drop cuts in at once with a flash, and the gap before it goes dark."""

    NAME = "Room Autopilot"

    class Config(RoomEffect.Config):
        calm_effect: Choice = Field(  # type: ignore[valid-type]
            AUTO, description="What plays when the music is quiet (an intro, an outro)"
        )
        groove_effect: Choice = Field(  # type: ignore[valid-type]
            AUTO,
            description="What plays in the groove, the body of the song, and when it comes "
            "back after a drop",
        )
        pause_effect: Choice = Field(  # type: ignore[valid-type]
            AUTO, description="What plays when the bass drops out for a breakdown"
        )
        build_effect: Choice = Field(  # type: ignore[valid-type]
            AUTO, description="What plays as the music builds up to a drop"
        )
        drop_effect: Choice = Field(  # type: ignore[valid-type]
            AUTO, description="What plays when the bass comes back in a drop"
        )
        new_gradient: bool = Field(
            True,
            description="A new gradient at every change (otherwise the effects keep the "
            "gradient set here)",
        )
        new_cut: bool = Field(
            True,
            description="A new way of cutting the room (sections, layout, how they move) "
            "at every change, for the effects that cut it",
        )
        change_every: CoercedInt = Field(
            16,
            description="Bars of one phase after which something else plays, as long as "
            "the song stays in it (0 to change only when the song does)",
            ge=0,
            le=128,
        )
        fade: CoercedFloat = Field(
            0.5,
            description="Seconds an effect takes to give way to the next (the drop cuts in at once)",
            ge=0.0,
            le=4.0,
        )
        blackout: bool = Field(
            True,
            description="Everything goes dark for the gap of silence before a drop",
        )
        sensitivity: CoercedFloat = Field(
            0.5,
            description="How readily a breakdown, a build-up and a drop are heard (higher "
            "hears them on softer music, and more often)",
            ge=0.0,
            le=1.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        self.structure = Structure(self.config.sensitivity)
        self._bass_now = 0.0
        self._rest_now = 0.0
        # What the song is doing now, and what the effect playing was chosen for
        self._target = CALM
        self._shown = CALM
        self._waited = 0.0
        self._child: RoomEffect | None = None
        self._child_name = ""
        self._previous: RoomEffect | None = None
        self._fade_left = 0.0
        self._fade_total = 0.0
        self._flash = 0.0
        self._gradient = self.config.gradient
        self._bar = 0
        self._bars_here = 0
        # Each phase plays its own set round in an order of its own
        self._orders = {
            phase: [int(i) for i in self._rng.permutation(len(pool))]
            for phase, pool in AUTO_POOLS.items()
        }
        self._turn = dict.fromkeys(AUTO_POOLS, 0)
        self._failed = 0

    @property
    def playing(self) -> str:
        """The name of the effect playing, and of the phase of the song it was chosen for."""
        return f"{self._child_name} ({PHASES[self._shown]})"

    @override
    def config_updated(self, config: Config) -> None:
        if not hasattr(self, "structure"):
            return
        self.structure.set(config.sensitivity, self.structure.build_seconds)
        if not config.new_gradient:
            self._gradient = config.gradient
        if self._child is not None:
            self._child.update_config(
                {"gradient": self._gradient, "speed": float(config.speed)}
            )
        chosen = getattr(config, CHOSEN[self._shown])
        if chosen != AUTO and chosen != self._child_name:
            # Another effect was picked for what is playing now: it takes over at once
            self._switch(self._shown, urgent=True)

    @override
    def audio_data_updated(self, data: AudioAnalysisSource) -> None:
        super().audio_data_updated(data)
        self._bass_now = float(data.lows_power())
        self._rest_now = (float(data.mids_power()) + float(data.high_power())) / 2
        for child in (self._child, self._previous):
            if child is not None:
                clear = getattr(getattr(child, "melbank", None), "cache_clear", None)
                if clear is not None:
                    clear()
                child.audio_data_updated(data)

    @override
    def glow(self) -> float:
        # What plays is dimmed to a glow in the quiet by its own effect
        return 1.0

    def _pick(self, phase: int) -> str:
        """The name of the effect to play for a phase."""
        chosen = getattr(self.config, CHOSEN[phase])
        if chosen != AUTO:
            return str(chosen)
        pool = [name for name in AUTO_POOLS[phase] if name in EFFECTS]
        order = self._orders[phase]
        for _ in range(len(pool)):
            name = pool[order[self._turn[phase] % len(pool)]]
            self._turn[phase] += 1
            if name != self._child_name or len(pool) == 1:
                return name
        return pool[0]

    def _spawn(self, name: str, fresh: bool) -> RoomEffect:
        """An effect of the room, set up as if it had been started with this one, and as
        far into the music."""
        effect = EFFECTS[name]
        if self.config.new_gradient and not fresh:
            self._gradient = str(self._rng.choice(list(GRADIENTS.values())))
        settings: dict[str, object] = {
            "gradient": self._gradient,
            "speed": float(self.config.speed),
        }
        if self.config.new_cut and not fresh:
            settings |= new_cut(effect, self._rng)
        child = effect(self._ledfx, effect.config_model().model_validate(settings))
        # Its own chances are drawn from this one's, so that a seeded Autopilot repeats itself
        vars(child)["_rng"] = np.random.default_rng(int(self._rng.integers(2**32)))
        child.pixels = np.zeros((self.size, 3))
        # What activating an effect does, but for listening: the audio comes through this one
        for base in (*effect.__bases__, effect):
            if hasattr(base, "on_activate"):
                base.on_activate(child, self.size)
        child.audio = self.audio
        child.adopt(self)
        borrow = getattr(child, "borrow", None)
        if borrow is not None:
            borrow(self.structure)
        return child

    def _switch(self, phase: int, urgent: bool = False) -> None:
        """Play what suits a phase of the song, the old effect fading out under it."""
        name = self._pick(phase)
        self._shown = phase
        self._bars_here = 0
        self._waited = 0.0
        fresh = self._child is None
        child = self._spawn(name, fresh)
        self._previous = self._child
        self._child = child
        self._child_name = name
        cuts = urgent or phase == DROP
        self._fade_total = self._fade_left = (
            0.0 if cuts or fresh else float(self.config.fade)
        )
        if cuts and not fresh:
            self._previous = None
        if phase == DROP:
            self._flash = FLASH
        _LOGGER.debug("Autopilot plays %s for %s", name, PHASES[phase])

    def _render_child(self, child: RoomEffect) -> FloatArray:
        child.now = self.now
        child.passed = self.passed
        child.render()
        return np.asarray(child.pixels, dtype=float)

    @override
    def draw(self, dt: float) -> FloatArray:
        real = self.step()
        structure = self.structure
        structure.update(real, self._bass_now, self._rest_now, self.loudness)
        # The gap before a drop belongs to the build-up that leads to it
        if structure.changed:
            self._target = BUILD if structure.state == CUT else structure.state
            self._waited = 0.0
        # Bars are counted in the music's beats, whatever the speed
        bar = int(self.cycle / self.pace // BAR)
        new_bar = bar > self._bar
        self._bars_here += max(0, bar - self._bar)
        self._bar = bar
        self._waited += real
        if (
            self._child is None
            or (self._target == DROP and self._shown != DROP)
            or (self._target != self._shown and (new_bar or self._waited >= MAX_WAIT))
        ):
            self._switch(self._target)
        elif (
            self.config.change_every
            and new_bar
            and self._bars_here >= self.config.change_every
        ):
            self._switch(self._shown)
        child = self._child
        assert child is not None
        try:
            frame = self._render_child(child)
            if self._previous is not None:
                before = self._render_child(self._previous)
                self._fade_left -= real
                if self._fade_left <= 0 or self._fade_total <= 0:
                    self._previous = None
                else:
                    mix = 1 - self._fade_left / self._fade_total
                    frame = before * (1 - mix) + frame * mix
        except Exception:
            _LOGGER.exception(
                "Autopilot: %s failed, playing something else", self._child_name
            )
            self._failed += 1
            self._previous = None
            if self._failed > 5:
                raise
            self._switch(self._shown, urgent=True)
            return np.zeros((self.size, 3))
        self._flash *= float(np.exp(-real * FLASH_FADE))
        if self._flash > 0.01:
            frame = mix_white(frame, self._flash)
        if self.config.blackout and structure.state == CUT:
            return np.zeros((self.size, 3))
        return frame
