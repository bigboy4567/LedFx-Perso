"""The Corsair effects: the real layouts of the gear, and each effect doing what it says."""

import typing
from collections.abc import Callable

import numpy as np
import pytest
from numpy.typing import NDArray

from ledfx.effects import Effect
from ledfx.effects.audio import AudioReactiveEffect
from ledfx.effects.desk_comets import DeskComets
from ledfx.effects.desk_meter import DeskMeter
from ledfx.effects.desk_ping_pong import DeskPingPong
from ledfx.effects.desk_pulse import DeskPulse
from ledfx.effects.desk_rainbow import DeskRainbow
from ledfx.effects.desk_spectrum import DeskSpectrum
from ledfx.effects.desk_sweep import DeskSweep
from ledfx.effects.fan_crossfire import FanCrossfire
from ledfx.effects.fan_drums import FanDrums
from ledfx.effects.fan_flare import FanFlare
from ledfx.effects.fan_flutter import FanFlutter
from ledfx.effects.fan_gate import FanGate
from ledfx.effects.fan_groove import FanGroove
from ledfx.effects.fan_kaleidoscope import FanKaleidoscope
from ledfx.effects.fan_lasers import FanLasers
from ledfx.effects.fan_liquid import FanLiquid
from ledfx.effects.fan_moire import FanMoire
from ledfx.effects.fan_plasma import FanPlasma
from ledfx.effects.fan_pulse import FanPulse
from ledfx.effects.fan_quake import FanQuake
from ledfx.effects.fan_shimmer import FanShimmer
from ledfx.effects.fan_sidechain import FanSidechain
from ledfx.effects.fan_siren import FanSiren
from ledfx.effects.fan_sparks import FanSparks
from ledfx.effects.fan_spokes import FanSpokes
from ledfx.effects.fan_theremin import FanTheremin
from ledfx.effects.fan_thermal import FanThermal
from ledfx.effects.key_aurora import KeyAurora
from ledfx.effects.key_bounce import KeyBounce
from ledfx.effects.key_bouncing_logo import KeyBouncingLogo
from ledfx.effects.key_breathe import KeyBreathe
from ledfx.effects.key_climb import KeyClimb
from ledfx.effects.key_color_wheel import KeyColorWheel
from ledfx.effects.key_crossfire import KeyCrossfire
from ledfx.effects.key_drum_kit import KeyDrumKit
from ledfx.effects.key_equalizer import KeyEqualizer
from ledfx.effects.key_fire import KeyFire
from ledfx.effects.key_fireflies import KeyFireflies
from ledfx.effects.key_fireworks import KeyFireworks
from ledfx.effects.key_flare import KeyFlare
from ledfx.effects.key_fountain import KeyFountain
from ledfx.effects.key_gate import KeyGate
from ledfx.effects.key_glitch import KeyGlitch
from ledfx.effects.key_groove import KeyGroove
from ledfx.effects.key_kaleidoscope import KeyKaleidoscope
from ledfx.effects.key_lanes import KeyLanes
from ledfx.effects.key_lasers import KeyLasers
from ledfx.effects.key_lava_lamp import KeyLavaLamp
from ledfx.effects.key_level import KeyLevel
from ledfx.effects.key_liquid import KeyLiquid
from ledfx.effects.key_marquee import KeyMarquee, text_bitmap
from ledfx.effects.key_meteors import KeyMeteors
from ledfx.effects.key_moire import KeyMoire
from ledfx.effects.key_notes import KeyNotes
from ledfx.effects.key_ocean import KeyOcean
from ledfx.effects.key_plasma import KeyPlasma
from ledfx.effects.key_pong import KeyPong
from ledfx.effects.key_quake import KeyQuake
from ledfx.effects.key_radar import KeyRadar
from ledfx.effects.key_radial_eq import KeyRadialEq
from ledfx.effects.key_rain import KeyRain
from ledfx.effects.key_rainbow import KeyRainbow
from ledfx.effects.key_raindrops import KeyRaindrops
from ledfx.effects.key_ripple import KeyRipple
from ledfx.effects.key_rows import KeyRows
from ledfx.effects.key_scanner import KeyScanner
from ledfx.effects.key_sidechain import KeySidechain
from ledfx.effects.key_spectrogram import KeySpectrogram
from ledfx.effects.key_spiral import KeySpiral
from ledfx.effects.key_split import KeySplit
from ledfx.effects.key_spotlight import KeySpotlight
from ledfx.effects.key_starburst import KeyStarburst
from ledfx.effects.key_storm import KeyStorm
from ledfx.effects.key_strobe import KeyStrobe
from ledfx.effects.key_theremin import KeyTheremin
from ledfx.effects.key_thermal import KeyThermal
from ledfx.effects.key_timer import KeyTimer
from ledfx.effects.key_tunnel import KeyTunnel
from ledfx.effects.key_twinkle import KeyTwinkle
from ledfx.effects.key_warp import KeyWarp
from ledfx.effects.key_wave import KeyWave
from ledfx.effects.key_wipe import KeyWipe
from ledfx.effects.mat_alternate import MatAlternate
from ledfx.effects.mat_drum_kit import MatDrumKit
from ledfx.effects.mat_echo import MatEcho
from ledfx.effects.mat_flare import MatFlare
from ledfx.effects.mat_flutter import MatFlutter
from ledfx.effects.mat_fold import MatFold
from ledfx.effects.mat_gate import MatGate
from ledfx.effects.mat_liquid import MatLiquid
from ledfx.effects.mat_overload import MatOverload
from ledfx.effects.mat_plasma import MatPlasma
from ledfx.effects.mat_shimmer import MatShimmer
from ledfx.effects.mat_shuttle import MatShuttle
from ledfx.effects.mat_sidechain import MatSidechain
from ledfx.effects.mat_siren import MatSiren
from ledfx.effects.mat_sparkle import MatSparkle
from ledfx.effects.mat_spectrum import MatSpectrum
from ledfx.effects.mat_spin import MatSpin
from ledfx.effects.mat_split import MatSplit
from ledfx.effects.mat_storm import MatStorm
from ledfx.effects.mat_strobe import MatStrobe
from ledfx.effects.mat_theremin import MatTheremin
from ledfx.effects.mat_thermal import MatThermal
from ledfx.effects.mat_wipe import MatWipe
from ledfx.effects.mouse_meter import MouseMeter
from ledfx.effects.mouse_mood import MouseMood
from ledfx.effects.mouse_pulse import MousePulse
from ledfx.effects.mouse_rainbow import MouseRainbow
from ledfx.effects.mouse_strobe import MouseStrobe
from ledfx.effects.pump_collide import PumpCollide
from ledfx.effects.pump_comets import PumpComets
from ledfx.effects.pump_drums import PumpDrums
from ledfx.effects.pump_echo import PumpEcho
from ledfx.effects.pump_flutter import PumpFlutter
from ledfx.effects.pump_fold import PumpFold
from ledfx.effects.pump_gate import PumpGate
from ledfx.effects.pump_groove import PumpGroove
from ledfx.effects.pump_liquid import PumpLiquid
from ledfx.effects.pump_moire import PumpMoire
from ledfx.effects.pump_overload import PumpOverload
from ledfx.effects.pump_quake import PumpQuake
from ledfx.effects.pump_shimmer import PumpShimmer
from ledfx.effects.pump_sidechain import PumpSidechain
from ledfx.effects.pump_split import PumpSplit
from ledfx.effects.pump_spokes import PumpSpokes
from ledfx.effects.pump_storm import PumpStorm
from ledfx.effects.pump_strobe import PumpStrobe
from ledfx.effects.pump_thermal import PumpThermal
from ledfx.effects.pump_wipe import PumpWipe
from ledfx.effects.ram_bounce import RamBounce
from ledfx.effects.ram_center_pulse import RamCenterPulse
from ledfx.effects.ram_crossfire import RamCrossfire
from ledfx.effects.ram_drum_kit import RamDrumKit
from ledfx.effects.ram_echo import RamEcho
from ledfx.effects.ram_fire import RamFire
from ledfx.effects.ram_flare import RamFlare
from ledfx.effects.ram_flutter import RamFlutter
from ledfx.effects.ram_fold import RamFold
from ledfx.effects.ram_gate import RamGate
from ledfx.effects.ram_lasers import RamLasers
from ledfx.effects.ram_liquid import RamLiquid
from ledfx.effects.ram_meter import RamMeter
from ledfx.effects.ram_mirror_meter import RamMirrorMeter
from ledfx.effects.ram_overload import RamOverload
from ledfx.effects.ram_plasma import RamPlasma
from ledfx.effects.ram_quake import RamQuake
from ledfx.effects.ram_shimmer import RamShimmer
from ledfx.effects.ram_sidechain import RamSidechain
from ledfx.effects.ram_strobe import RamStrobe
from ledfx.effects.ram_theremin import RamTheremin
from ledfx.effects.ram_thermal import RamThermal
from ledfx.effects.ram_wipe import RamWipe
from ledfx.effects.rig_wave import RigWave
from ledfx.effects.utils import corsair
from ledfx.effects.utils.corsair import (
    BAR,
    CORSAIR_CATEGORY,
    FAN_HUB,
    FAN_RIM,
    G_KEY,
    KEY,
    LOGO,
    WALL_LEDS,
    CorsairEffect,
    aio_layout,
    desk_layout,
    fan_layout,
    keyboard_layout,
    keyboard_rows,
    mat_height,
    mat_layout,
    ram_layout,
    rig_layout,
)
from ledfx.effects.utils.corsair_moves import device_shape
from tests import test_custom_effects as custom
from tests.test_custom_effects import FPS, FakeAudio, frame, literal_options, run

CORSAIR_EFFECTS: list[type[AudioReactiveEffect]] = [
    RamMeter,
    KeyRipple,
    KeyEqualizer,
    RigWave,
    FanPulse,
    FanSparks,
    PumpSplit,
    RamCenterPulse,
    RamFire,
    RamMirrorMeter,
    RamPlasma,
    KeyFire,
    KeyPlasma,
    KeyRadar,
    KeyRain,
    KeyRows,
    KeyScanner,
    KeySpotlight,
    KeyTwinkle,
    KeyWave,
    MatSparkle,
    MatSplit,
    MousePulse,
    FanSiren,
    PumpCollide,
    PumpStrobe,
    RamBounce,
    RamStrobe,
    KeyAurora,
    KeyBreathe,
    KeyFireworks,
    KeyLavaLamp,
    KeyPong,
    KeyRainbow,
    KeySpectrogram,
    KeySpiral,
    KeySplit,
    KeyStorm,
    KeyStrobe,
    KeyWarp,
    MatSiren,
    MatSpectrum,
    MatStrobe,
    MouseMood,
    FanKaleidoscope,
    FanPlasma,
    PumpComets,
    PumpStorm,
    RamDrumKit,
    KeyBounce,
    KeyBouncingLogo,
    KeyColorWheel,
    KeyDrumKit,
    KeyFireflies,
    KeyFountain,
    KeyGlitch,
    KeyKaleidoscope,
    KeyLevel,
    KeyMarquee,
    KeyMeteors,
    KeyNotes,
    KeyOcean,
    KeyRadialEq,
    KeyRaindrops,
    KeyTimer,
    KeyTunnel,
    MatDrumKit,
    MatPlasma,
    MatStorm,
    MouseMeter,
    MouseRainbow,
    MouseStrobe,
    DeskSweep,
    DeskComets,
    DeskMeter,
    DeskPingPong,
    DeskSpectrum,
    DeskRainbow,
    DeskPulse,
]
# Ten more for each device, every one of them following the music
NEW_DEVICE_EFFECTS: list[type[AudioReactiveEffect]] = [
    FanCrossfire,
    FanDrums,
    FanGate,
    FanLasers,
    FanLiquid,
    FanQuake,
    FanShimmer,
    FanSidechain,
    FanSpokes,
    FanThermal,
    KeyClimb,
    KeyCrossfire,
    KeyGate,
    KeyLanes,
    KeyLasers,
    KeyLiquid,
    KeyQuake,
    KeySidechain,
    KeyStarburst,
    KeyThermal,
    MatAlternate,
    MatEcho,
    MatGate,
    MatLiquid,
    MatOverload,
    MatShimmer,
    MatShuttle,
    MatSidechain,
    MatSpin,
    MatThermal,
    PumpDrums,
    PumpEcho,
    PumpGate,
    PumpLiquid,
    PumpOverload,
    PumpQuake,
    PumpShimmer,
    PumpSidechain,
    PumpSpokes,
    PumpThermal,
    RamCrossfire,
    RamEcho,
    RamGate,
    RamLasers,
    RamLiquid,
    RamOverload,
    RamQuake,
    RamShimmer,
    RamSidechain,
    RamThermal,
]
# Five more for each device, the same way
MORE_DEVICE_EFFECTS: list[type[AudioReactiveEffect]] = [
    KeyTheremin,
    KeyWipe,
    KeyMoire,
    KeyFlare,
    KeyGroove,
    MatTheremin,
    MatWipe,
    MatFlare,
    MatFold,
    MatFlutter,
    FanTheremin,
    FanMoire,
    FanFlare,
    FanGroove,
    FanFlutter,
    PumpWipe,
    PumpMoire,
    PumpFold,
    PumpGroove,
    PumpFlutter,
    RamTheremin,
    RamWipe,
    RamFold,
    RamFlare,
    RamFlutter,
]
CORSAIR_EFFECTS += NEW_DEVICE_EFFECTS + MORE_DEVICE_EFFECTS
# The pixel counts of the gear as the bridge streams it, and of its two groups, then of
# the wall alone and after the whole desk
GEAR_COUNTS = [16, 24, 40, 48, 112, 134, 150, 262, 412]

E = typing.TypeVar("E", bound=AudioReactiveEffect)


def make(cls: type[E], count: int, **config: object) -> E:
    effect = custom.make(cls, count, **config)
    # No audio pipeline here: a fixed spectrum, the bass louder than the treble
    vars(effect)["melbank"] = lambda filtered=False, size=0: np.linspace(
        1.0, 0.2, size or 24
    )
    return effect


def test_corsair_effects_share_their_own_category() -> None:
    assert {
        cls
        for cls in Effect.registry().values()
        if getattr(cls, "CATEGORY", None) == CORSAIR_CATEGORY
    } == set(CORSAIR_EFFECTS)


@pytest.mark.parametrize("cls", CORSAIR_EFFECTS, ids=lambda cls: cls.__name__)
@pytest.mark.parametrize("count", [1, 2, 7, *GEAR_COUNTS, 37555])
def test_renders_valid_frames_with_every_option(
    cls: type[AudioReactiveEffect], count: int
) -> None:
    configs: list[dict[str, str]] = [{}]
    configs += [{name: value} for name, value in literal_options(cls)]
    for config in configs:
        effect = make(cls, count, **config)
        lit = False
        for index in range(90):
            hit = index % 15 == 0
            audio = FakeAudio(
                beat=hit, onset=hit, lows=0.8, mids=0.4, highs=0.3, bar=index / 30 % 4
            )
            pixels = frame(effect, audio)
            assert pixels.shape == (count, 3), config
            assert np.isfinite(pixels).all(), config
            assert pixels.min() >= 0, config
            assert pixels.max() <= 255, config
            lit = lit or pixels.max() > 0
        assert lit, f"{cls.__name__} {config} never lit up"


def test_keyboard_layout_is_the_k95_platinum() -> None:
    board = keyboard_layout(134)
    zones = board.zone.tolist()
    assert (
        zones.count(KEY),
        zones.count(BAR),
        zones.count(LOGO),
        zones.count(G_KEY),
    ) == (108, 19, 1, 6)
    # The light bar runs along the top, the G keys down the left edge
    assert board.y[board.zone == BAR].max() < 0.05
    assert board.x[board.zone == G_KEY].max() < 0.01
    # The bridge sends the keys column by column, from left to right
    assert (np.diff(board.x) >= -1e-9).all()


def test_fan_layout_is_three_fans_of_rim_and_hub() -> None:
    fans = fan_layout(48)
    for fan in range(3):
        mine = fans.fan == fan
        assert np.count_nonzero(mine & (fans.ring == FAN_RIM)) == 12
        assert np.count_nonzero(mine & (fans.ring == FAN_HUB)) == 4
    # The bridge sweeps the stack from the top: the first LED is the top of the top fan
    assert (fans.fan[0], fans.ring[0], fans.angle[0]) == (0, FAN_RIM, 0.0)


def test_aio_ram_and_mat_layouts() -> None:
    aio = aio_layout(24)
    assert aio.pump[:16].all()
    assert not aio.pump[16:].any()
    assert aio.fan[16:].tolist() == [0] * 4 + [1] * 4
    ram = ram_layout(40)
    assert ram.stick.tolist() == [stick for stick in range(4) for _ in range(10)]
    # Each stick is read from its top
    assert ram.height[0] == 1.0
    assert ram.height[9] == 0.0
    mat = mat_layout(16)
    assert mat.mouse.tolist() == [False] * 15 + [True]
    assert min(mat.along[:15]) == 0.0


def test_rig_layouts_follow_the_device_groups() -> None:
    every = rig_layout(262)
    assert every.stages == 5
    assert np.bincount(every.stage).tolist() == [134, 16, 48, 24, 40]
    inside = rig_layout(112)
    assert np.bincount(inside.stage).tolist() == [48, 24, 40]
    assert rig_layout(100).stages == 1


def test_the_wall_ends_the_chain() -> None:
    assert WALL_LEDS == 150
    desk = rig_layout(262 + WALL_LEDS)
    assert desk.stages == 6
    assert np.bincount(desk.stage).tolist() == [134, 16, 48, 24, 40, 150]
    # It follows the bass, from one end of the wall to the other
    assert (desk.band[desk.stage == 5] == 0).all()
    wall = desk.local[desk.stage == 5]
    assert wall.min() == 0
    assert wall.max() == 1
    assert (np.diff(wall) > 0).all()
    # The devices before it are laid out as they were without it
    assert desk.local[:262].tolist() == rig_layout(262).local.tolist()
    # The PC alone with the wall would count 262 LEDs, the whole desk's: the whole desk wins
    assert 112 + WALL_LEDS == 262
    assert rig_layout(262).stages == 5


def rim_lit(pixels: NDArray[np.float64], fan: int, above: float = 100) -> int:
    fans = fan_layout(48)
    rim = (fans.fan == fan) & (fans.ring == FAN_RIM)
    return int(np.count_nonzero(pixels[rim].max(axis=1) > above))


def test_ram_meter_gives_each_stick_its_band() -> None:
    effect = make(RamMeter, 40, peaks=False)
    run(effect, 1, FakeAudio(lows=1.0, mids=1.0, highs=1.0))
    pixels = run(effect, 1, FakeAudio(lows=1.0, mids=0.0, highs=0.0))
    lit = [
        int(np.count_nonzero(pixels[stick * 10 : stick * 10 + 10].max(axis=1) > 100))
        for stick in range(4)
    ]
    assert lit[0] >= 9
    assert lit[0] > lit[1] > lit[3]


def test_key_ripple_spreads_from_the_middle_and_flashes_the_logo() -> None:
    effect = make(KeyRipple, 134, origin="Middle", speed=1.0)
    pixels = run(effect, 0.1, FakeAudio(onset=True))
    board = keyboard_layout(134)
    distance = np.hypot(board.x - 0.5, (board.y - 0.5) * 0.31)
    near, far = pixels[distance < 0.15].mean(), pixels[distance > 0.4].mean()
    assert near > far * 3
    assert pixels[board.zone == LOGO].min() > 100


def test_key_equalizer_stands_the_bass_taller_than_the_treble() -> None:
    effect = make(KeyEqualizer, 134, gain=1.0)
    pixels = run(effect, 0.5, FakeAudio(lows=0.3, mids=0.3, highs=0.3))
    board = keyboard_layout(134)
    keys = board.zone == KEY
    lit = pixels.max(axis=1) > 100
    left = np.count_nonzero(lit & keys & (board.x < 0.4)) / np.count_nonzero(
        keys & (board.x < 0.4)
    )
    right = np.count_nonzero(lit & keys & (board.x > 0.7)) / np.count_nonzero(
        keys & (board.x > 0.7)
    )
    assert left > right + 0.2
    # The light bar fills from the left with the volume
    bar = np.flatnonzero(board.zone == BAR)
    assert lit[bar[0]]
    assert not lit[bar[-1]]


def test_rig_wave_runs_from_the_keyboard_to_the_ram() -> None:
    effect = make(RigWave, 262, speed=3.0, glow=False)
    rig = rig_layout(262)
    early = run(effect, 0.1, FakeAudio(beat=True))
    assert early[rig.stage == 0].max() > early[rig.stage == 4].max()
    later = run(effect, 1.4)
    assert later[rig.stage == 4].max() > later[rig.stage == 0].max()


def test_the_chain_enters_the_wall_by_its_last_led(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rig = rig_layout(262 + WALL_LEDS)
    wall = rig.stage == 5
    # The LEDs themselves keep their order, but the way through the wall starts at the end
    assert (np.diff(rig.local[wall]) > 0).all()
    assert rig.along[wall][0] == 1
    assert rig.along[wall][-1] == 0
    assert (np.diff(rig.along[wall]) < 0).all()
    # Every other device is entered at its start, as before
    assert rig.along[~wall].tolist() == rig.local[~wall].tolist()
    # Any other strip is just a strip
    assert rig_layout(100).along.tolist() == rig_layout(100).local.tolist()
    monkeypatch.setattr(corsair, "WALL_ENTERED_AT_END", False)
    assert rig_layout(262 + WALL_LEDS).along.tolist() == rig.local.tolist()


def test_rig_wave_enters_the_wall_by_its_last_led() -> None:
    count = 262 + WALL_LEDS
    effect = make(RigWave, count, speed=3.0, glow=False)
    rig = rig_layout(count)
    wall = np.flatnonzero(rig.stage == 5)
    run(effect, 0.0, FakeAudio(beat=True))
    reached: dict[int, int] = {}
    for index in range(int(2.5 * FPS)):
        pixels = frame(effect, FakeAudio(beat=index == 0))
        for led in (int(wall[0]), int(wall[-1])):
            if led not in reached and pixels[led].max() > 120:
                reached[led] = index
    # The last LED of the wall, next to the RAM, lights before the first, at the far end
    assert reached[int(wall[-1])] < reached[int(wall[0])]


def test_rig_wave_goes_on_to_the_wall() -> None:
    count = 262 + WALL_LEDS
    effect = make(RigWave, count, speed=3.0, glow=False)
    rig = rig_layout(count)
    early = run(effect, 0.1, FakeAudio(beat=True))
    assert early[rig.stage == 0].max() > early[rig.stage == 5].max()
    later = run(effect, 1.8)
    assert later[rig.stage == 5].max() > later[rig.stage == 0].max()


# The ten more effects for each device


def plain_gradient(values: NDArray[np.float64]) -> NDArray[np.float64]:
    return np.full((np.size(values), 3), 255.0)


def plain(effect: E) -> E:
    """The effect with a white gradient, so brightness alone shows its pattern."""
    vars(effect)["get_gradient_color_vectorized1d"] = plain_gradient
    return effect


SILENCE = FakeAudio(lows=0.0, mids=0.0, highs=0.0)
LOUD = FakeAudio(lows=1.0, mids=1.0, highs=1.0)
BASS = FakeAudio(lows=1.0, mids=0.0, highs=0.0)
TREBLE = FakeAudio(lows=0.0, mids=0.0, highs=1.0)


def brightest(
    pixels: NDArray[np.float64], where: NDArray[np.float64], mask: NDArray[np.bool_]
) -> float:
    """Where, by the given measure, the brightest LED of the mask is."""
    chosen = np.flatnonzero(mask)
    return float(where[chosen[np.argmax(pixels[chosen].sum(axis=1))]])


def lit(pixels: NDArray[np.float64], above: float = 100) -> NDArray[np.bool_]:
    return pixels.max(axis=1) > above


def test_fan_pulse_spreads_from_the_hub_to_the_rim() -> None:
    effect = plain(make(FanPulse, 48, speed=2.0))
    fans = fan_layout(48)
    hub, rim = fans.ring == FAN_HUB, fans.ring == FAN_RIM
    early = frame(effect, FakeAudio(beat=True))
    assert early[hub].mean() > early[rim].mean() * 2
    later = run(effect, 0.6, SILENCE)
    assert later[rim].mean() > later[hub].mean()


def test_fan_sparks_lights_rim_leds_on_each_hit() -> None:
    effect = make(FanSparks, 48, sparks_per_hit=5)
    before = run(effect, 0.2, SILENCE)
    assert np.count_nonzero(before.min(axis=1) > 200) == 0
    pixels = frame(effect, FakeAudio(onset=True))
    sparks = pixels.min(axis=1) > 200
    assert np.count_nonzero(sparks) == 5
    assert (fan_layout(48).ring[sparks] == FAN_RIM).all()


def test_pump_split_shows_the_bass_left_and_the_treble_right() -> None:
    pixels = run(make(PumpSplit, 24), 1, BASS)
    assert lit(pixels[9:16]).all()
    assert not lit(pixels[1:8]).any()
    assert pixels[16:20].max() > 200 > pixels[20:24].max()


def stick_sums(pixels: NDArray[np.float64]) -> list[float]:
    ram = ram_layout(40)
    return [float(pixels[ram.stick == stick].sum()) for stick in range(4)]


def test_ram_fire_burns_from_the_bottom_of_the_sticks() -> None:
    loud = run(make(RamFire, 40, flicker=0.0), 1, BASS)
    quiet = run(make(RamFire, 40, flicker=0.0), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.3
    ram = ram_layout(40)
    assert loud[ram.height == 0].sum() > loud[ram.height == 1].sum() * 2


def test_ram_center_pulse_spreads_from_the_middle_of_the_bank() -> None:
    effect = plain(make(RamCenterPulse, 40, speed=1.5))
    distance = effect._distance
    near, far = distance < 0.25, distance > 0.55
    early = run(effect, 0.1, FakeAudio(beat=True))
    assert early[near].mean() > early[far].mean()
    later = run(effect, 0.35, SILENCE)
    assert later[far].mean() > later[near].mean()


def test_ram_mirror_meter_spreads_the_bass_on_the_outer_sticks() -> None:
    pixels = run(plain(make(RamMirrorMeter, 40)), 1, BASS)
    ram = ram_layout(40)
    on = lit(pixels)
    outer = (ram.stick == 0) | (ram.stick == 3)
    assert on[outer].all()
    # The inner sticks get only a share of the bass, round their middles
    assert on[~outer].sum() < on[outer].sum() / 2
    assert not on[~outer & (ram.height > 0.9)].any()


def test_ram_plasma_glows_brighter_with_the_bass() -> None:
    loud = run(make(RamPlasma, 40), 1, BASS)
    quiet = run(make(RamPlasma, 40), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.5


def board_mask(zone: int) -> NDArray[np.bool_]:
    return keyboard_layout(134).zone == zone


def test_key_rain_falls_from_the_back_of_the_board_to_the_front() -> None:
    effect = make(KeyRain, 134, rain=0.2)
    board = keyboard_layout(134)
    keys = board.zone == KEY
    early = run(
        effect, 0.15, FakeAudio(onset=True, lows=0.0, mids=0.0, highs=0.0)
    ).copy()
    later = run(effect, 0.5, SILENCE)
    assert brightest(early, board.y, keys) < brightest(later, board.y, keys)


def test_key_fire_burns_from_the_front_row() -> None:
    loud = run(make(KeyFire, 134, flicker=0.0), 1, BASS)
    quiet = run(make(KeyFire, 134, flicker=0.0), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.2
    board = keyboard_layout(134)
    keys = board.zone == KEY
    assert (
        loud[keys & (board.y > 0.85)].mean() > loud[keys & (board.y < 0.3)].mean() * 2
    )


def test_key_wave_grows_taller_with_the_volume() -> None:
    loud = make(KeyWave, 134)
    run(loud, 1, LOUD)
    quiet = make(KeyWave, 134)
    run(quiet, 1, SILENCE)
    assert loud._height > quiet._height + 0.2


def test_key_spotlight_widens_with_the_volume_and_jumps_on_the_beat() -> None:
    loud = plain(make(KeySpotlight, 134))
    quiet = plain(make(KeySpotlight, 134))
    loud_pixels = run(loud, 1, LOUD)
    quiet_pixels = run(quiet, 1, SILENCE)
    assert np.count_nonzero(lit(loud_pixels)) > np.count_nonzero(lit(quiet_pixels)) * 2
    aim = loud._aim.copy()
    frame(loud, FakeAudio(beat=True))
    assert not np.allclose(loud._aim, aim)


def test_key_twinkle_flashes_keys_white_on_the_beat() -> None:
    effect = make(KeyTwinkle, 134, flashes_per_beat=10)
    before = run(effect, 0.3, SILENCE)
    assert np.count_nonzero(before.min(axis=1) > 250) == 0
    pixels = frame(effect, FakeAudio(beat=True))
    assert np.count_nonzero(pixels.min(axis=1) > 250) == 10


@pytest.mark.parametrize("beats, beam", [(1.0, 0.5), (2.5, 0.75), (3.5, 0.25)])
def test_key_scanner_sweeps_the_board_back_and_forth(beats: float, beam: float) -> None:
    effect = plain(make(KeyScanner, 134, beats_per_sweep=2.0))
    run(effect, 0.05, SILENCE)
    effect.song.beats = beats
    pixels = frame(effect)
    assert brightest(pixels, keyboard_layout(134).x, board_mask(KEY)) == pytest.approx(
        beam, abs=0.07
    )


def test_key_rows_stretch_the_bass_row_further_than_the_treble() -> None:
    effect = plain(make(KeyRows, 134, gain=1.0))
    pixels = run(effect, 0.5, LOUD)
    board = keyboard_layout(134)
    rows, count = keyboard_rows(board)
    on = lit(pixels)
    assert on[rows == count - 1].mean() > 0.9
    assert on[board.zone == BAR].mean() < 0.4


def test_key_plasma_glows_brighter_with_the_bass() -> None:
    effect = make(KeyPlasma, 134)
    loud = run(effect, 1, BASS).copy()
    assert not np.allclose(loud, frame(effect, BASS))
    quiet = run(make(KeyPlasma, 134), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.5


@pytest.mark.parametrize("beats, right", [(1.0, True), (3.0, False)])
def test_key_radar_sweeps_round_the_board(beats: float, right: bool) -> None:
    effect = make(KeyRadar, 134)
    run(effect, 0.05, SILENCE)
    effect.song.beats = beats
    pixels = frame(effect)
    x = brightest(pixels, keyboard_layout(134).x, board_mask(KEY))
    assert (x > 0.6) if right else (x < 0.4)


MAT = mat_layout(16)
EDGE = ~MAT.mouse


def test_mat_sparkle_sparks_the_mouse_on_a_hit_and_the_edge_with_the_treble() -> None:
    effect = make(MatSparkle, 16)
    pixels = frame(effect, FakeAudio(onset=True, lows=0.0, mids=0.0, highs=0.0))
    assert pixels[MAT.mouse].min() > 250
    assert pixels[EDGE].max() == 0
    busy = make(MatSparkle, 16, density=4.0)
    run(busy, 1, TREBLE)
    assert np.count_nonzero(busy._sparkles[EDGE] > 0.05) >= 3


def test_mat_split_shows_the_bass_left_and_the_treble_right() -> None:
    pixels = run(make(MatSplit, 16), 1, BASS)
    on = lit(pixels)
    left, right = EDGE & (MAT.along < 0.45), EDGE & (MAT.along > 0.55)
    assert on[left].all()
    assert not on[right].any()
    assert not on[MAT.mouse].any()
    assert lit(run(make(MatSplit, 16), 1, LOUD))[MAT.mouse].all()


def test_mouse_pulse_throbs_and_ripples_up_the_pad() -> None:
    effect = plain(make(MousePulse, 16))
    height = mat_height(MAT)
    early = frame(effect, FakeAudio(beat=True))
    assert early[MAT.mouse].min() > 200
    assert early[EDGE & (height > 0.8)].max() < 100
    later = run(effect, 0.4, SILENCE)
    middle = EDGE & (np.abs(height - 0.6) < 0.15)
    assert later[middle].mean() > later[EDGE & (height < 0.15)].mean()


FANS = fan_layout(48)
RIM = FANS.ring == FAN_RIM
HUB = FANS.ring == FAN_HUB


def fan_sums(pixels: NDArray[np.float64], mask: NDArray[np.bool_] = RIM) -> list[float]:
    return [float(pixels[mask & (FANS.fan == fan)].sum()) for fan in range(3)]


def test_fan_siren_spins_faster_when_loud() -> None:
    loud = make(FanSiren, 48)
    pixels = run(loud, 1, LOUD)
    quiet = make(FanSiren, 48)
    run(quiet, 1, SILENCE)
    assert loud._turn > quiet._turn * 2
    # Red on the top fan, blue on the one below
    top, middle = RIM & (FANS.fan == 0), RIM & (FANS.fan == 1)
    assert pixels[top, 0].sum() > pixels[top, 2].sum()
    assert pixels[middle, 2].sum() > pixels[middle, 0].sum()


def test_pump_collide_bursts_where_the_pulses_meet() -> None:
    effect = make(PumpCollide, 24, speed=0.8)
    frame(effect, FakeAudio(onset=True, lows=0.0, mids=0.0, highs=0.0))
    assert len(effect._pulses) == 1
    assert run(effect, 0.2, SILENCE)[16:].max() < 20
    assert run(effect, 0.5, SILENCE)[16:].max() > 100


def test_pump_strobe_flashes_the_pump_on_beats_and_the_fans_on_hits() -> None:
    beat = frame(make(PumpStrobe, 24), FakeAudio(beat=True))
    assert beat[:16].min() > 200
    assert beat[16:].max() == 0
    hit = frame(make(PumpStrobe, 24), FakeAudio(onset=True))
    assert hit[16:].min() > 200
    assert hit[:16].max() == 0


RAM = ram_layout(40)


@pytest.mark.parametrize(
    "order, sticks",
    [("Ping pong", [1, 2, 3, 2, 1, 0]), ("Left to right", [1, 2, 3, 0])],
)
def test_ram_strobe_flashes_the_sticks_in_order(order: str, sticks: list[int]) -> None:
    effect = make(RamStrobe, 40, order=order)
    seen: list[int] = []
    for _ in sticks:
        seen.append(int(np.argmax(stick_sums(frame(effect, FakeAudio(beat=True))))))
        run(effect, 0.3, SILENCE)
    assert seen == sticks


def test_ram_bounce_throws_the_bass_ball_highest() -> None:
    effect = make(RamBounce, 40)
    run(effect, 0.2, BASS)
    frame(effect, FakeAudio(beat=True, lows=1.0, mids=0.0, highs=0.0))
    run(effect, 0.25, BASS)
    assert effect.balls[0] > effect.balls[3] + 0.1


BOARD = keyboard_layout(134)
KEYS = BOARD.zone == KEY


def test_key_warp_streams_faster_when_loud() -> None:
    loud = make(KeyWarp, 134)
    quiet = make(KeyWarp, 134)
    start = loud._distances.copy()
    frame(loud, LOUD)
    frame(quiet, SILENCE)
    # Leaving out any star that went off the board and was reborn
    loud_moved, quiet_moved = loud._distances - start, quiet._distances - start
    kept = (loud_moved > 0) & (quiet_moved > 0)
    assert loud_moved[kept].sum() > quiet_moved[kept].sum() * 2


def test_key_fireworks_launch_from_the_front_and_burst() -> None:
    effect = make(KeyFireworks, 134)
    pixels = frame(effect, FakeAudio(beat=True))
    assert brightest(pixels, BOARD.y, KEYS) > 0.8
    run(effect, 0.7, SILENCE)
    assert len(effect._bursts) == 1


def test_key_aurora_hangs_from_the_light_bar() -> None:
    effect = make(KeyAurora, 134)
    total = np.zeros((134, 3))
    for _ in range(60):
        total += frame(effect, LOUD)
    assert total[KEYS & (BOARD.y < 0.3)].mean() > total[KEYS & (BOARD.y > 0.8)].mean()
    quiet = run(make(KeyAurora, 134), 1, SILENCE)
    assert total.sum() / 60 > quiet.sum() * 1.5


def test_key_spectrogram_scrolls_from_the_right() -> None:
    effect = plain(make(KeySpectrogram, 134, gain=1.0))
    early = run(effect, 0.1, LOUD).copy()
    right, left = KEYS & (BOARD.x > 0.95), KEYS & (BOARD.x < 0.5)
    assert early[right].mean() > early[left].mean() * 3
    later = run(effect, 3, LOUD)
    assert later[left].mean() > 50


def test_key_breathe_breathes_out_from_the_middle() -> None:
    effect = plain(make(KeyBreathe, 134, beats_per_breath=4.0, spread=0.6))
    run(effect, 0.05, LOUD)
    effect.song.beats = 2.0
    pixels = frame(effect, LOUD)
    distance = effect._distance
    assert pixels[distance < 0.2].mean() > pixels[distance > 0.8].mean() * 2


def test_key_strobe_flashes_a_third_each_beat_and_the_bar_on_hits() -> None:
    effect = make(KeyStrobe, 134)
    pixels = frame(effect, FakeAudio(beat=True))
    assert lit(pixels[KEYS & (BOARD.x < 0.3)]).all()
    assert not lit(pixels[KEYS & (BOARD.x > 0.4)]).any()
    assert lit(pixels[BOARD.zone == LOGO]).all()
    run(effect, 0.3, SILENCE)
    pixels = frame(effect, FakeAudio(beat=True))
    assert lit(pixels[KEYS & (BOARD.x > 0.37) & (BOARD.x < 0.63)]).all()
    pixels = frame(make(KeyStrobe, 134), FakeAudio(onset=True))
    assert lit(pixels[BOARD.zone == BAR]).all()
    assert not lit(pixels[KEYS]).any()


def test_key_lava_lamp_glows_hotter_with_the_bass() -> None:
    loud = run(make(KeyLavaLamp, 134), 1, BASS)
    quiet = run(make(KeyLavaLamp, 134), 1, SILENCE)
    assert loud.sum() > quiet.sum()


def test_key_pong_paddles_follow_the_ball() -> None:
    effect = make(KeyPong, 134)
    pixels = run(effect, 3, FakeAudio(beat=True))
    assert effect._top <= effect.ball[1] <= effect._bottom
    assert 0 < effect.ball[0] < 1
    assert np.abs(effect.paddles - effect.ball[1]).max() < 0.1
    assert lit(pixels[BOARD.x < 0.06], 150).any()


def test_key_rainbow_flows_with_the_song() -> None:
    effect = make(KeyRainbow, 134, tilt=0.0)
    before = run(effect, 0.05, SILENCE).copy()
    effect.song.beats = 1.0
    after = frame(effect)
    assert not np.allclose(before, after)
    # Upright bands: the keys in a column share a color
    column = np.flatnonzero(np.isclose(BOARD.x, BOARD.x[KEYS][0]))
    assert np.allclose(after[column], after[column[0]])


def test_key_storm_strikes_from_the_light_bar_to_the_front() -> None:
    pixels = frame(make(KeyStorm, 134), FakeAudio(onset=True))
    bolt = pixels.min(axis=1) > 150
    assert bolt[BOARD.y < 0.3].any()
    assert bolt[BOARD.y > 0.7].any()


def test_key_split_fills_the_bass_from_the_left_edge() -> None:
    pixels = run(make(KeySplit, 134), 1, BASS)
    on = lit(pixels)
    assert on[KEYS & (BOARD.x < 0.45)].all()
    assert not on[KEYS & (BOARD.x > 0.55)].any()


def test_key_spiral_turns_with_the_song() -> None:
    effect = make(KeySpiral, 134)
    before = run(effect, 0.05, LOUD).copy()
    effect.song.beats = 1.0
    assert not np.allclose(before, frame(effect, LOUD))


HEIGHT = mat_height(MAT)


def test_mat_strobe_flashes_the_sides_in_turn_and_the_mouse_on_hits() -> None:
    effect = make(MatStrobe, 16)
    left, right = EDGE & (MAT.along < 0.45), EDGE & (MAT.along > 0.55)
    first = frame(effect, FakeAudio(beat=True))
    assert lit(first[left]).all()
    assert not lit(first[right]).any()
    run(effect, 0.3, SILENCE)
    second = frame(effect, FakeAudio(beat=True))
    assert lit(second[right]).all()
    assert not lit(second[MAT.mouse]).any()
    assert lit(frame(effect, FakeAudio(onset=True))[MAT.mouse]).all()


def test_mat_spectrum_puts_the_bass_at_the_bottom() -> None:
    pixels = run(plain(make(MatSpectrum, 16, gain=1.0)), 0.5, LOUD)
    assert (
        pixels[EDGE & (HEIGHT < 0.2)].mean() > pixels[EDGE & (HEIGHT > 0.8)].mean() * 2
    )


@pytest.mark.parametrize("audio, red", [(BASS, True), (TREBLE, False)])
def test_mouse_mood_turns_red_for_bass_and_blue_for_treble(
    audio: FakeAudio, red: bool
) -> None:
    mouse = run(make(MouseMood, 16), 3, audio)[MAT.mouse][0]
    assert (mouse[0] > mouse[2]) if red else (mouse[2] > mouse[0])


def test_mat_siren_flashes_one_side_at_a_time() -> None:
    effect = make(MatSiren, 16)
    left, right = EDGE & (MAT.along < 0.45), EDGE & (MAT.along > 0.55)
    sides: set[str] = set()
    for _ in range(120):
        on = lit(frame(effect, SILENCE))
        assert not (on[left].any() and on[right].any())
        sides |= {"left"} if on[left].any() else set()
        sides |= {"right"} if on[right].any() else set()
    assert sides == {"left", "right"}


def test_ram_meter_takes_its_colors_from_the_settings() -> None:
    effect = make(
        RamMeter,
        40,
        bottom_color="#0000FF",
        middle_color="#0000FF",
        top_color="#0000FF",
        peak_color="#00FF00",
    )
    pixels = run(effect, 1, LOUD)
    ram = ram_layout(40)
    # The full sticks are blue all the way up, but for the green peak dots
    peaks = pixels[:, 1] > 200
    assert np.unique(ram.stick[peaks]).size == 4
    assert (pixels[~peaks, 2] > 200).all()
    assert pixels[~peaks, :2].max() == 0


# Twenty more for each device


def clock_at(
    hours: float, minutes: float, seconds: float
) -> Callable[[], tuple[float, float, float]]:
    def clock() -> tuple[float, float, float]:
        return hours, minutes, seconds

    return clock


QUIET_HIT = FakeAudio(onset=True, lows=0.0, mids=0.0, highs=0.0)


def rim_of(fan: int) -> NDArray[np.bool_]:
    return RIM & (FANS.fan == fan)


def test_fan_kaleidoscope_mirrors_each_rim() -> None:
    pixels = run(make(FanKaleidoscope, 48, mirrors=3), 0.5, LOUD)
    one = np.flatnonzero(rim_of(0) & np.isclose(FANS.angle, 1 / 12, atol=0.01))[0]
    other = np.flatnonzero(rim_of(0) & np.isclose(FANS.angle, 11 / 12, atol=0.01))[0]
    np.testing.assert_allclose(pixels[one], pixels[other], atol=1e-6)


def test_fan_plasma_glows_brighter_with_the_bass() -> None:
    loud = run(make(FanPlasma, 48), 1, BASS)
    quiet = run(make(FanPlasma, 48), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.5


def test_pump_comets_go_round_the_ring_and_flash_the_radiator() -> None:
    effect = make(PumpComets, 24)
    pixels = frame(effect, QUIET_HIT)
    assert pixels[16:].min() > 150
    assert lit(run(effect, 0.2, SILENCE)[:16], 30).any()


def test_pump_storm_strikes_the_ring() -> None:
    effect = make(PumpStorm, 24)
    run(effect, 0.1, SILENCE)
    pixels = frame(effect, FakeAudio(onset=True))
    assert pixels[:16].min(axis=1).max() > 200
    assert pixels[16:].min() > 100


def sticks_lit(pixels: NDArray[np.float64], above: float = 100) -> list[int]:
    on = lit(pixels, above)
    return [int(np.count_nonzero(on[RAM.stick == stick])) for stick in range(4)]


def test_ram_drum_kit_fills_the_kick_stick_on_the_beat() -> None:
    pixels = frame(
        make(RamDrumKit, 40), FakeAudio(beat=True, lows=0.0, mids=0.0, highs=0.0)
    )
    counts = sticks_lit(pixels)
    assert counts[0] == 10
    assert counts[1] == counts[2] == 0


def test_key_raindrops_land_and_ripple() -> None:
    effect = make(KeyRaindrops, 134, rain=0.2)
    frame(effect, QUIET_HIT)
    assert len(effect._drops) >= 2
    assert lit(run(effect, 0.2, SILENCE), 50).any()


def test_key_ocean_rolls_rougher_with_the_bass() -> None:
    loud = run(make(KeyOcean, 134), 1, BASS)
    quiet = run(make(KeyOcean, 134), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.3


def test_key_bounce_throws_the_balls_up_on_the_beat() -> None:
    effect = make(KeyBounce, 134, balls=2)
    run(effect, 1, SILENCE)
    frame(effect, FakeAudio(beat=True))
    assert (effect.balls[:, 3] > 0).all()
    effect.update_config({"balls": 4})
    frame(effect)
    assert len(effect.balls) == 4


def test_key_fireflies_glow_on_the_board() -> None:
    effect = make(KeyFireflies, 134, fireflies=5)
    seen = np.zeros(134, dtype=bool)
    for _ in range(120):
        seen |= lit(frame(effect, LOUD), 60)
    assert seen.sum() >= 3
    assert len(effect._places) == 5


def test_key_glitch_inverts_the_board_on_a_hit() -> None:
    assert frame(make(KeyGlitch, 134), QUIET_HIT).min() > 150


def test_key_level_fills_the_board_from_the_front_row() -> None:
    pixels = run(
        plain(make(KeyLevel, 134)), 1, FakeAudio(lows=0.15, mids=0.15, highs=0.15)
    )
    on = lit(pixels)
    assert on[KEYS & (BOARD.y > 0.9)].all()
    assert not on[KEYS & (BOARD.y < 0.3)].any()


def test_key_radial_eq_puts_the_bass_in_the_middle() -> None:
    pixels = run(plain(make(KeyRadialEq, 134, gain=1.0)), 0.5, LOUD)
    distance = np.hypot(BOARD.x - 0.5, (BOARD.y - 0.5) * 0.31)
    assert pixels[distance < 0.1].mean() > pixels[distance > 0.4].mean() * 2


def test_key_color_wheel_turns_with_the_song() -> None:
    effect = make(KeyColorWheel, 134)
    before = frame(effect, LOUD).copy()
    effect.song.beats = 2.0
    assert not np.allclose(before, frame(effect, LOUD))


def test_key_notes_light_the_column_of_the_note() -> None:
    pixels = run(make(KeyNotes, 134), 0.3, FakeAudio(pitch=60))
    assert brightest(pixels, BOARD.x, KEYS) < 1 / 12


def test_key_bouncing_logo_stays_on_the_board() -> None:
    effect = make(KeyBouncingLogo, 134, speed=1.0)
    hues: set[float] = set()
    for _ in range(4):
        run(effect, 1, LOUD)
        hues.add(round(effect.hue, 3))
        assert 0 < effect.logo[0] < 1
    assert len(hues) > 1


def test_key_drum_kit_lights_the_front_rows_on_the_kick() -> None:
    pixels = frame(
        make(KeyDrumKit, 134), FakeAudio(beat=True, lows=0.0, mids=0.0, highs=0.0)
    )
    assert lit(pixels[KEYS & (BOARD.y > 0.9)]).all()
    assert not lit(pixels[KEYS & (BOARD.y < 0.5)]).any()


def test_key_timer_runs_the_board_down_from_the_left() -> None:
    effect = plain(make(KeyTimer, 134, beats=16))
    run(effect, 1.5, SILENCE)
    effect.song.beats = 8.0
    on = lit(frame(effect))
    assert not on[KEYS & (BOARD.x < 0.45)].any()
    assert on[KEYS & (BOARD.x > 0.55)].all()


def test_key_marquee_spells_out_the_text() -> None:
    bitmap = text_bitmap("I")
    assert bitmap.shape == (5, 4 + 6)
    assert bitmap[0, :3].all()
    assert bitmap[2].tolist()[:3] == [False, True, False]
    assert lit(frame(make(KeyMarquee, 134, text="I"))).any()
    assert not lit(frame(make(KeyMarquee, 134, text=" "))).any()


def test_key_tunnel_rushes_out_with_the_song() -> None:
    effect = make(KeyTunnel, 134)
    before = frame(effect, LOUD).copy()
    effect.song.beats = 0.5
    assert not np.allclose(before, frame(effect, LOUD))


def test_key_meteors_fall_on_a_hit() -> None:
    effect = make(KeyMeteors, 134)
    frame(effect, QUIET_HIT)
    assert lit(run(effect, 0.3, SILENCE), 50).any()


def test_key_kaleidoscope_glows_with_the_music() -> None:
    loud = run(make(KeyKaleidoscope, 134), 1, LOUD)
    quiet = run(make(KeyKaleidoscope, 134), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.5


def test_key_fountain_throws_water_up_from_the_front_row() -> None:
    effect = make(KeyFountain, 134)
    frame(effect, FakeAudio(beat=True))
    assert len(effect._drops) == 8
    run(effect, 0.2, SILENCE)
    assert (effect._drops[:, 1] > 0.05).all()


def test_mat_plasma_glows_brighter_with_the_bass() -> None:
    loud = run(make(MatPlasma, 16), 1, BASS)
    quiet = run(make(MatPlasma, 16), 1, SILENCE)
    assert loud.sum() > quiet.sum() * 1.5


def test_mat_storm_runs_down_a_side_and_grounds_at_the_mouse() -> None:
    effect = make(MatStorm, 16)
    frame(effect, QUIET_HIT)
    pixels = run(effect, 0.12, SILENCE)
    assert pixels[MAT.mouse].min() > 150


def test_mat_drum_kit_kicks_the_bottom_and_the_mouse() -> None:
    pixels = frame(
        make(MatDrumKit, 16), FakeAudio(beat=True, lows=0.0, mids=0.0, highs=0.0)
    )
    assert lit(pixels[MAT.mouse]).all()
    assert lit(pixels[EDGE & (HEIGHT < 0.3)]).all()
    assert not lit(pixels[EDGE & (HEIGHT > 0.5)]).any()


def test_mouse_rainbow_cycles_and_colors_the_pad() -> None:
    effect = make(MouseRainbow, 16)
    before = run(effect, 0.1, LOUD)[MAT.mouse].copy()
    effect.song.beats = 4.0
    after = frame(effect, LOUD)
    assert not np.allclose(before, after[MAT.mouse])
    assert lit(after[EDGE & (HEIGHT < 0.2)], 30).all()


def test_mouse_strobe_flashes_the_mouse_on_hits() -> None:
    pixels = frame(make(MouseStrobe, 16), QUIET_HIT)
    assert pixels[MAT.mouse].min() > 200
    assert pixels[EDGE].max() < 50


@pytest.mark.parametrize(
    "audio, red", [(LOUD, True), (FakeAudio(lows=0.05, mids=0.05, highs=0.05), False)]
)
def test_mouse_meter_turns_red_when_loud(audio: FakeAudio, red: bool) -> None:
    mouse = run(make(MouseMeter, 16), 1, audio)[MAT.mouse][0]
    assert (mouse[0] > mouse[1]) if red else (mouse[1] > mouse[0])


# Across the whole desk: the keyboard, the mat and mouse, then the PC

DESK = desk_layout(262)


def test_desk_layout_runs_from_the_keyboard_over_the_mouse_to_the_pc() -> None:
    assert DESK.x.min() == 0
    assert DESK.x.max() == 1
    assert DESK.x[:134].max() <= 0.42
    assert (DESK.x[134:150] >= 0.46).all()
    assert (DESK.x[134:150] <= 0.58).all()
    assert (DESK.x[150:] >= 0.64).all()
    pc_only = desk_layout(112)
    assert pc_only.x.min() == 0
    assert desk_layout(5).x.tolist() == [0, 0.25, 0.5, 0.75, 1]


def test_desk_layout_puts_the_wall_above_the_pc() -> None:
    desk = desk_layout(262 + WALL_LEDS)
    # The desk is laid out exactly as without the wall
    assert desk.x[:262].tolist() == DESK.x.tolist()
    wall = desk.x[262:]
    assert wall.min() == pytest.approx(0.64)
    assert wall.max() == pytest.approx(1.0)
    assert (np.diff(wall) > 0).all()
    # It runs along the wall across the width of the PC, at the top of the room
    pc = DESK.x[150:]
    assert wall.min() <= pc.min() + 1e-9
    assert wall.max() >= pc.max() - 1e-9
    assert (desk.height[262:] == 1).all()
    assert desk.height[262:].min() > desk.height[:262].max()


def test_desk_layout_can_run_the_wall_the_other_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(corsair, "WALL_REVERSED", True)
    wall = desk_layout(262 + WALL_LEDS).x[262:]
    assert (np.diff(wall) < 0).all()
    assert wall.min() == pytest.approx(0.64)
    assert wall.max() == pytest.approx(1.0)


def test_desk_sweep_crosses_the_desk_with_the_song() -> None:
    effect = plain(make(DeskSweep, 262, beats_per_sweep=2.0))
    run(effect, 0.05, SILENCE)
    effect.song.beats = 1.0
    everywhere = np.ones(262, dtype=bool)
    assert brightest(frame(effect), DESK.x, everywhere) == pytest.approx(0.5, abs=0.05)


def test_desk_comets_fly_from_the_keyboard_into_the_pc() -> None:
    effect = plain(make(DeskComets, 262, speed=1.2))
    frame(effect, QUIET_HIT)
    early = run(effect, 0.1, SILENCE).copy()
    assert early[DESK.x < 0.15].max() > 100
    assert early[DESK.x > 0.64].max() < 10
    later = run(effect, 0.5, SILENCE)
    assert later[DESK.x > 0.64].mean() > 50


def test_desk_comets_land_in_the_pc_and_the_wall() -> None:
    count = 262 + WALL_LEDS
    desk = desk_layout(count)
    effect = plain(make(DeskComets, count, speed=1.2))
    frame(effect, QUIET_HIT)
    early = run(effect, 0.1, SILENCE).copy()
    assert early[desk.x < 0.1].max() > 100
    assert early[desk.x >= 0.62].max() < 10
    # The wall above the PC lights up with it
    later = run(effect, 0.5, SILENCE)
    assert later[desk.x >= 0.62].mean() > 50
    assert later[262:].mean() > 50


def test_desk_meter_reaches_the_pc_only_when_loud() -> None:
    pixels = run(
        plain(make(DeskMeter, 262)), 1, FakeAudio(lows=0.2, mids=0.2, highs=0.2)
    )
    on = lit(pixels)
    assert on[DESK.x < 0.3].all()
    assert not on[DESK.x > 0.64].any()
    assert lit(run(plain(make(DeskMeter, 262)), 1, LOUD))[DESK.x > 0.64].all()


def test_desk_ping_pong_crosses_the_desk_each_beat() -> None:
    effect = plain(make(DeskPingPong, 262, beats_per_shot=1.0))
    run(effect, 0.05, SILENCE)
    effect.song.beats = 0.5
    middle = (DESK.x > 0.15) & (DESK.x < 0.85)
    assert brightest(frame(effect), DESK.x, middle) == pytest.approx(0.5, abs=0.05)
    effect.song.beats = 1.0
    pixels = frame(effect)
    # The ball just hit the PC's end, which flashes
    assert pixels[DESK.x > 0.9].min() > 200


def test_desk_spectrum_puts_the_bass_in_the_pc() -> None:
    pixels = run(plain(make(DeskSpectrum, 262, gain=1.0)), 0.5, LOUD)
    assert pixels[DESK.x > 0.9].mean() > pixels[DESK.x < 0.1].mean() * 2


def test_desk_rainbow_flows_across_the_desk() -> None:
    effect = make(DeskRainbow, 262)
    before = frame(effect, LOUD).copy()
    assert not np.allclose(before[0], before[200])
    effect.song.beats = 1.0
    assert not np.allclose(before, frame(effect, LOUD))


def test_desk_pulse_thumps_the_pc_and_rolls_out_to_the_keyboard() -> None:
    effect = plain(make(DeskPulse, 262, speed=1.0))
    first = frame(effect, FakeAudio(beat=True)).copy()
    assert first[DESK.x > 0.64].mean() > 200
    assert first[DESK.x < 0.3].max() < 10
    later = run(effect, 0.5, SILENCE)
    everywhere = np.ones(262, dtype=bool)
    assert brightest(later, DESK.x, everywhere) == pytest.approx(0.5, abs=0.06)


def test_desk_pulse_thumps_the_pc_and_the_wall() -> None:
    count = 262 + WALL_LEDS
    desk = desk_layout(count)
    effect = plain(make(DeskPulse, count, speed=1.0))
    first = frame(effect, FakeAudio(beat=True)).copy()
    assert first[desk.x >= 0.62].mean() > 200
    assert first[262:].mean() > 200
    assert first[desk.x < 0.2].max() < 10


# Ten more for each device, all of them following the music

# The pixel count of the device each effect is drawn for, by the start of its name
DEVICE_COUNTS = {"Key": 134, "Mat": 16, "Fan": 48, "Pump": 24, "RAM": 40}


def song(index: int) -> FakeAudio:
    """A frame of a song: kicks, hits, bands that rise and fall, and a moving tempo."""
    t = index / 60
    return FakeAudio(
        beat=index % 30 == 0,
        onset=index % 20 == 5,
        lows=0.5 + 0.5 * np.sin(t * 2.1),
        mids=0.5 + 0.5 * np.sin(t * 3.3),
        highs=0.5 + 0.5 * np.sin(t * 5.7),
        bar=index / 30 % 4,
        pitch=60 + index // 40,
    )


def listening(effect: E) -> E:
    """The effect with a spectrum that follows its three bands, as a real one follows the song."""
    assert isinstance(effect, CorsairEffect)

    def spectrum(filtered: bool = False, size: int = 0) -> NDArray[np.float64]:
        return np.interp(np.linspace(0, 1, size or 24), [0, 0.5, 1], effect.levels)

    vars(effect)["melbank"] = spectrum
    return effect


@pytest.mark.parametrize(
    "cls", NEW_DEVICE_EFFECTS + MORE_DEVICE_EFFECTS, ids=lambda cls: cls.__name__
)
def test_follows_the_music_and_rests_in_silence(
    cls: type[AudioReactiveEffect],
) -> None:
    count = DEVICE_COUNTS[cls.NAME.split()[0]]
    quiet = listening(make(cls, count))
    silent = np.array([frame(quiet, SILENCE).copy() for _ in range(180)])[60:]
    playing = listening(make(cls, count))
    played = np.array([frame(playing, song(index)).copy() for index in range(240)])[60:]
    # The music changes what it shows, and keeps it moving
    assert np.abs(played.mean(axis=0) - silent.mean(axis=0)).mean() > 4
    assert np.abs(np.diff(played, axis=0)).mean() > 0.3
    # Silence leaves it all but still
    assert np.abs(np.diff(silent, axis=0)).mean() < 1


def test_sidechain_ducks_on_the_kick_and_swells_back() -> None:
    effect = make(KeySidechain, 134)
    before = run(effect, 1, LOUD).mean()
    ducked = frame(effect, FakeAudio(beat=True, lows=1.0, mids=1.0, highs=1.0)).mean()
    assert ducked < before * 0.3
    assert run(effect, 0.4, LOUD).mean() > before * 0.9


def test_thermal_heats_the_bass_fan_first() -> None:
    pixels = run(make(FanThermal, 48), 2, BASS)
    # The bottom fan answers to the bass, the top one to the treble
    assert pixels[FANS.fan == 2].sum() > pixels[FANS.fan == 0].sum() * 3


def test_gate_chops_the_light_with_the_tempo() -> None:
    effect = make(RamGate, 40)
    played = [frame(effect, song(index)).copy() for index in range(120)]
    patterns = {tuple(lit(pixels, 50)) for pixels in played}
    assert len(patterns) > 4
    # In silence the open steps keep only a faint glow
    assert run(make(RamGate, 40), 1, SILENCE).max() < 15


def test_shimmer_sparkles_white_with_the_treble() -> None:
    def sparkles(pixels: NDArray[np.float64]) -> int:
        return int(np.count_nonzero(pixels.min(axis=1) > 200))

    assert sparkles(run(make(MatShimmer, 16), 1, SILENCE)) == 0
    effect = make(MatShimmer, 16, sparkle=4.0)
    assert max(sparkles(frame(effect, TREBLE).copy()) for _ in range(60)) > 0


def test_quake_cracks_open_on_the_kick() -> None:
    effect = make(PumpQuake, 24)
    before = run(effect, 0.5, LOUD)
    assert np.count_nonzero(before.min(axis=1) > 220) == 0
    after = frame(effect, FakeAudio(beat=True, lows=1.0, mids=1.0, highs=1.0))
    assert np.count_nonzero(after.min(axis=1) > 220) > 0


def test_liquid_fills_higher_when_loud() -> None:
    def filled(audio: FakeAudio) -> float:
        effect = make(RamLiquid, 40, slosh=0.0)
        run(effect, 2, audio)
        return float(np.mean([lit(frame(effect, audio), 60).sum() for _ in range(60)]))

    assert filled(LOUD) > filled(FakeAudio(lows=0.1, mids=0.1, highs=0.1)) + 10


def test_overload_charges_with_the_bass_then_blows() -> None:
    effect = make(MatOverload, 16, charge_speed=4.0)
    run(effect, 0.5, BASS)
    assert effect.charge > 0.1
    charges = [effect.charge]
    for _ in range(600):
        frame(effect, BASS)
        charges.append(effect.charge)
    # Once full it empties at once, in a flash
    assert min(np.diff(charges)) < -0.5


def test_echo_fades_away_through_the_sticks() -> None:
    effect = make(RamEcho, 40)
    first = frame(effect, FakeAudio(beat=True))
    assert first[RAM.stick == 0].max() > 200
    assert first[RAM.stick == 3].max() < 5
    later = run(effect, 0.8, SILENCE)
    assert later[RAM.stick == 3].max() > later[RAM.stick == 0].max()


def test_lasers_fire_from_one_side_of_the_board() -> None:
    effect = plain(make(KeyLasers, 134))
    pixels = frame(effect, FakeAudio(onset=True, lows=1.0, mids=1.0, highs=1.0))
    assert brightest(pixels, BOARD.x, KEYS) < 0.1
    later = run(effect, 0.2, LOUD)
    assert 0.2 < brightest(later, BOARD.x, KEYS) < 0.9


def test_crossfire_beams_close_in_then_burst() -> None:
    effect = plain(make(KeyCrossfire, 134))
    early = run(effect, 0.1, FakeAudio(beat=True))
    middle = np.abs(BOARD.x - 0.5) < 0.1
    ends = np.abs(BOARD.x - 0.5) > 0.4
    assert early[ends].max() > 150
    assert early[middle].max() < 50
    burst = run(effect, 0.85, SILENCE)
    assert burst[middle].max() > 150


def test_spokes_multiply_with_the_volume() -> None:
    quiet = make(FanSpokes, 48)
    run(quiet, 2, FakeAudio(lows=0.05, mids=0.05, highs=0.05))
    loud = make(FanSpokes, 48)
    run(loud, 2, LOUD)
    assert round(quiet.spokes) <= 2
    assert round(loud.spokes) >= 5


def test_drums_flash_the_pump_on_the_kick() -> None:
    pixels = frame(make(PumpDrums, 24), FakeAudio(beat=True))
    assert pixels[:16].max(axis=1).min() > 150
    assert pixels[16:].max() < 60


def test_key_starburst_goes_off_on_a_hit() -> None:
    effect = make(KeyStarburst, 134)
    assert run(effect, 0.5, SILENCE).max() == 0
    frame(effect, FakeAudio(onset=True))
    assert effect.bursts.shape[0] == 1
    assert lit(run(effect, 0.1, SILENCE), 50).sum() > 3


def test_key_lanes_run_the_kick_along_the_front_row() -> None:
    effect = make(KeyLanes, 134)
    pixels = run(effect, 0.3, FakeAudio(beat=True))
    rows, count = keyboard_rows(BOARD)
    shining = lit(pixels, 120)
    assert shining.any()
    assert (rows[shining] == count - 1).all()


def test_key_climb_climbs_a_row_each_beat() -> None:
    effect = make(KeyClimb, 134)
    for _ in range(3):
        frame(effect, FakeAudio(beat=True))
        run(effect, 0.2, LOUD)
    assert effect.top == 2


def test_mat_shuttle_runs_faster_when_loud() -> None:
    quiet = make(MatShuttle, 16)
    run(quiet, 0.3, FakeAudio(lows=0.1, mids=0.1, highs=0.1))
    loud = make(MatShuttle, 16)
    run(loud, 0.3, LOUD)
    assert loud.place > quiet.place * 2


def test_mat_spin_turns_back_on_the_kick() -> None:
    effect = make(MatSpin, 16)
    run(effect, 0.2, LOUD)
    turning = effect.phase
    assert turning > 0
    frame(effect, FakeAudio(beat=True, lows=1.0, mids=1.0, highs=1.0))
    run(effect, 0.3, LOUD)
    assert effect.phase < turning


def test_mat_alternate_swaps_halves_on_each_hit() -> None:
    effect = plain(make(MatAlternate, 16))
    edge = ~MAT.mouse
    before = run(effect, 0.5, LOUD)
    odd = np.zeros(16, dtype=bool)
    odd[np.argsort(MAT.along[edge])[1::2]] = True
    assert before[odd].mean() < before[edge & ~odd].mean()
    frame(effect, FakeAudio(onset=True, lows=1.0, mids=1.0, highs=1.0))
    after = run(effect, 0.5, LOUD)
    assert after[odd].mean() > after[edge & ~odd].mean()


# Five more for each device, the same way


def test_theremin_follows_the_note_along_the_device() -> None:
    effect = make(KeyTheremin, 134)
    run(effect, 0.6, FakeAudio(pitch=84))
    assert effect.place > 0.9
    run(effect, 0.6, FakeAudio(pitch=36))
    assert effect.place < 0.1
    assert run(make(KeyTheremin, 134), 1, SILENCE).max() < 5


def test_theremin_without_a_note_follows_the_treble() -> None:
    effect = make(MatTheremin, 16)
    run(effect, 0.6, TREBLE)
    assert effect.place > 0.8
    run(effect, 0.6, BASS)
    assert effect.place < 0.2


def test_wipe_runs_a_new_color_across_on_each_beat() -> None:
    effect = make(KeyWipe, 134)
    before = run(effect, 1, LOUD).copy()
    after = run(effect, 0.15, FakeAudio(beat=True, lows=1.0, mids=1.0, highs=1.0))
    left, right = BOARD.x < 0.15, BOARD.x > 0.85
    # The beat's color has reached the left end, and not yet the right
    assert np.abs(after[left] - before[left]).mean() > 20
    assert np.abs(after[right] - before[right]).mean() < 5
    # Given time, it has crossed the whole board
    done = run(effect, 1, LOUD)
    assert np.abs(done[right] - before[right]).mean() > 20


def test_moire_only_moves_with_the_music() -> None:
    effect = make(FanMoire, 48)
    still = frame(effect, SILENCE).copy()
    assert np.allclose(frame(effect, SILENCE), still)
    first = frame(effect, LOUD).copy()
    assert not np.allclose(run(effect, 0.3, LOUD), first)


def test_flare_lights_one_part_and_never_the_same_twice() -> None:
    effect = make(FanFlare, 48)
    part = device_shape("fans", 48).part
    quiet = FakeAudio(onset=True, lows=0.2, mids=0.2, highs=0.2)
    previous = -1
    for _ in range(6):
        shining = frame(effect, quiet).min(axis=1) > 140
        flared = set(part[shining].tolist())
        assert len(flared) == 1
        (current,) = flared
        assert shining.sum() == (part == current).sum()
        assert current != previous
        previous = current
        run(effect, 0.5, SILENCE)


def test_fold_stands_the_bass_in_the_middle() -> None:
    effect = listening(make(RamFold, 40))
    pixels = run(effect, 1, BASS)
    middle = pixels[(RAM.stick == 1) | (RAM.stick == 2)].sum()
    outer = pixels[(RAM.stick == 0) | (RAM.stick == 3)].sum()
    assert middle > outer * 3
    assert run(listening(make(RamFold, 40)), 1, SILENCE).max() < 20


def test_groove_repeats_every_beat_of_the_song() -> None:
    effect = plain(make(KeyGroove, 134, waves=1.0, punch=0.0))
    start = frame(effect, LOUD).copy()
    effect.song.beats = 0.5
    assert not np.allclose(frame(effect, LOUD), start)
    effect.song.beats = 1.0
    assert np.allclose(frame(effect, LOUD), start, atol=1)


def test_flutter_follows_the_band_of_each_led() -> None:
    band = device_shape("mat", 16).band
    pixels = run(make(MatFlutter, 16), 1.5, BASS).copy()
    bass_leds, treble_leds = band == 0, band == 2
    assert pixels[bass_leds].mean() > pixels[treble_leds].mean() * 4
