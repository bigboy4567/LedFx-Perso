"""Five more Room effects: fireflies, a race, packets, a solar system and a ballad."""

from __future__ import annotations

import numpy as np
import pytest
from numpy.typing import NDArray

from ledfx.effects.room_ballad import SWAY_BEATS, RoomBallad
from ledfx.effects.room_fireflies import RoomFireflies
from ledfx.effects.room_packets import SPEED, RoomPackets
from ledfx.effects.room_race import RoomRace
from ledfx.effects.room_solar_system import MOON_TURNS, RoomSolarSystem
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS, room_layout
from tests.test_custom_effects import FPS, FakeAudio, frame
from tests.test_room_effects import COUNT, ROOM, STAGE, WALL, make, plain

SILENCE = FakeAudio(lows=0.0, mids=0.0, highs=0.0)
BASS = FakeAudio(lows=1.0, mids=0.0, highs=0.0)
TREBLE = FakeAudio(lows=0.0, mids=0.0, highs=1.0)
# Hard stops: the gradient is red for a third of it, then green, then blue
THIRDS = (
    "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(255, 0, 0) 32%, rgb(0, 255, 0) 34%, "
    "rgb(0, 255, 0) 65%, rgb(0, 0, 255) 67%, rgb(0, 0, 255) 100%)"
)
RED_TO_BLUE = "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(0, 0, 255) 100%)"


def groove(index: int) -> FakeAudio:
    """A kick every half second, a hit of the treble between them, over steady music."""
    phase = index % 30
    return FakeAudio(
        beat=phase == 0,
        onset=phase in (0, 15),
        lows=0.9 if phase < 6 else 0.45,
        mids=0.6 if phase % 15 < 5 else 0.35,
        highs=0.7 if phase in (15, 16, 17) else 0.3,
    )


def play(effect, seconds: float, audio=groove, start: int = 0) -> NDArray[np.float64]:
    pixels = frame(effect, audio(start) if callable(audio) else audio)
    for index in range(1, int(seconds * FPS)):
        pixels = frame(effect, audio(start + index) if callable(audio) else audio)
    return pixels


# ---- fireflies ---------------------------------------------------------------------------


def test_every_led_is_a_part_of_one_firefly_and_there_are_as_many_as_asked() -> None:
    effect = make(RoomFireflies, COUNT, fireflies=30)
    assert set(effect._owner.tolist()) == set(range(30))
    assert len(effect._phase) == 30
    # With fewer LEDs than fireflies there is one for each LED
    small = make(RoomFireflies, 7, fireflies=50)
    assert len(small._phase) == 7
    assert sorted(set(small._owner.tolist())) == list(range(7))


def test_a_firefly_lights_a_patch_of_the_room_all_in_one_color_and_brightness() -> None:
    effect = make(RoomFireflies, COUNT, fireflies=12)
    pixels = play(effect, 1.0)
    for firefly in range(12):
        patch = pixels[effect._owner == firefly]
        assert np.allclose(patch, patch[0])


def test_at_first_they_blink_at_random_and_the_beats_bring_them_in_step() -> None:
    effect = make(RoomFireflies, COUNT)
    play(effect, 0.5)
    scattered, order = effect.coherence, effect.order
    assert scattered < 0.65
    play(effect, 10.0, start=30)
    assert effect.coherence > 0.9
    assert effect.order > 0.8 > order
    assert effect.coherence > scattered + 0.3


def test_without_a_pull_they_stay_as_they_were() -> None:
    effect = make(RoomFireflies, COUNT, pull=0.0)
    play(effect, 12.0)
    assert effect.coherence < 0.7


def test_a_stronger_pull_brings_them_in_step_sooner() -> None:
    def coherence(pull: float) -> float:
        effect = make(RoomFireflies, COUNT, pull=pull)
        play(effect, 2.5)
        return effect.coherence

    assert coherence(3.0) > coherence(0.3) + 0.1


def test_when_the_beats_stop_they_drift_apart_again() -> None:
    effect = make(RoomFireflies, COUNT)
    play(effect, 12.0)
    together = effect.coherence
    assert together > 0.9
    # Music goes on, with no beat in it
    play(effect, 40.0, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    assert effect.order < 0.2
    assert effect.coherence < together - 0.15


def test_in_step_the_whole_room_flashes_on_the_beat_and_is_dim_between() -> None:
    effect = plain(make(RoomFireflies, COUNT))
    play(effect, 12.0)
    after_beat, between = [], []
    for index in range(360, 420):
        pixels = frame(effect, groove(index))
        (
            after_beat
            if index % 30 in (1, 2)
            else between
            if index % 30 in (20, 21)
            else []
        ).append(pixels.mean())
    assert np.mean(after_beat) > 3 * np.mean(between)


def test_the_louder_the_music_the_brighter_they_flash() -> None:
    effect = make(RoomFireflies, COUNT)
    play(effect, 6.0)
    loud = max(frame(effect, groove(i)).mean() for i in range(180, 210))

    def soft(index: int) -> FakeAudio:
        return FakeAudio(beat=index % 30 == 0, lows=0.1, mids=0.1, highs=0.1)

    # (the music is read against its own recent peaks, so it takes a while to read as soft)
    play(effect, 5.0, audio=soft, start=210)
    quiet = max(frame(effect, soft(i)).mean() for i in range(510, 540))
    assert loud > 1.5 * quiet


def test_they_stand_still_when_the_music_stops() -> None:
    effect = make(RoomFireflies, COUNT)
    play(effect, 6.0)
    play(effect, 4.0, audio=SILENCE)
    phases = effect._phase.copy()
    play(effect, 3.0, audio=SILENCE)
    assert np.allclose(effect._phase, phases, atol=2e-3)


def test_the_speed_makes_them_blink_faster() -> None:
    def blinks(speed: float) -> int:
        effect = plain(make(RoomFireflies, COUNT, speed=speed))
        play(effect, 8.0)
        level = np.array(
            [frame(effect, groove(240 + i)).mean() for i in range(4 * FPS)]
        )
        return int(((level[1:] > level.mean()) & (level[:-1] <= level.mean())).sum())

    assert blinks(2.0) >= 1.6 * blinks(1.0)


# ---- the race ----------------------------------------------------------------------------


def test_each_racer_runs_faster_with_its_own_part_of_the_music() -> None:
    for audio, racer in (
        (BASS, LOWS),
        (FakeAudio(lows=0.0, mids=1.0, highs=0.0), MIDS),
        (TREBLE, HIGHS),
    ):
        effect = make(RoomRace, COUNT)
        play(effect, 1.2, audio=audio)
        position = effect._position
        assert position[racer] == position.max()
        assert position[racer] > 1.8 * np.delete(position, racer).max()


def test_the_first_to_the_end_of_the_room_wins_and_floods_it_with_its_color() -> None:
    effect = make(RoomRace, COUNT, gradient=THIRDS)
    pixels = None
    for _ in range(12 * FPS):
        pixels = frame(effect, BASS)
        if effect.wins.sum():
            break
    assert effect.wins.tolist() == [1, 0, 0]
    assert pixels is not None
    # The bass is the red racer: the room is red
    assert pixels[:, 0].mean() > 2 * (pixels[:, 1].mean() + pixels[:, 2].mean())
    assert pixels[:, 0].mean() > 60
    # And the race starts again
    assert effect._position.max() == 0.0
    play(effect, 1.0, audio=BASS)
    assert effect._position[LOWS] > 0.1


def test_the_other_racers_win_with_their_own_colors() -> None:
    for audio, racer, channel in (
        (FakeAudio(lows=0.0, mids=1.0, highs=0.0), MIDS, 1),
        (TREBLE, HIGHS, 2),
    ):
        effect = make(RoomRace, COUNT, gradient=THIRDS)
        pixels = None
        for _ in range(12 * FPS):
            pixels = frame(effect, audio)
            if effect.wins.sum():
                break
        assert effect.wins[racer] == 1
        assert pixels is not None
        assert pixels[:, channel].mean() > 2 * (
            pixels[:, :].sum(axis=1).mean() - pixels[:, channel].mean()
        )


def test_a_racer_has_a_tail_behind_it_and_nothing_ahead() -> None:
    effect = plain(make(RoomRace, COUNT))
    pixels = play(effect, 0.6, audio=BASS)
    head = float(effect._position[LOWS])
    path = ROOM.path
    behind = pixels[(path < head) & (path > head - 0.08), 0].mean()
    ahead = pixels[(path > head + 0.05) & (path < head + 0.2), 0].mean()
    assert behind > 4 * ahead


def test_a_longer_tail_lights_more_of_the_room() -> None:
    def lit(tail: float) -> int:
        effect = plain(make(RoomRace, COUNT, tail=tail))
        pixels = play(effect, 0.8, audio=BASS)
        return int((pixels.max(axis=1) > 60).sum())

    assert lit(0.35) > lit(0.04) + 20


def test_the_wins_are_counted_over_the_laps() -> None:
    effect = make(RoomRace, COUNT)
    play(effect, 25.0)
    assert effect.wins.sum() >= 4


def test_the_racers_stand_still_when_the_music_stops() -> None:
    effect = make(RoomRace, COUNT)
    play(effect, 1.0)
    play(effect, 4.0, audio=SILENCE)
    position = effect._position.copy()
    play(effect, 2.0, audio=SILENCE)
    assert np.allclose(effect._position, position, atol=2e-3)


def test_the_speed_makes_the_race_quicker() -> None:
    def laps(speed: float) -> int:
        effect = make(RoomRace, COUNT, speed=speed)
        play(effect, 20.0)
        return int(effect.wins.sum())

    assert laps(3.0) >= 2 * laps(1.0)


# ---- packets -----------------------------------------------------------------------------


def test_each_part_of_the_music_sends_its_own_packet() -> None:
    kick = make(RoomPackets, COUNT)
    frame(kick, FakeAudio(beat=True, lows=0.9, mids=0.0, highs=0.0))
    assert kick._band.tolist() == [LOWS]
    # A hit of the mids, of the treble
    for audio, band in (
        (FakeAudio(lows=0.0, mids=1.0, highs=0.0), MIDS),
        (FakeAudio(lows=0.0, mids=0.0, highs=1.0), HIGHS),
    ):
        effect = make(RoomPackets, COUNT)
        frame(effect, SILENCE)
        frame(effect, audio)
        assert band in effect._band.tolist()
    # Slower and bigger for the bass, faster and smaller for the treble
    assert (
        SPEED[LOWS] * 1.1 < SPEED[MIDS] * 0.9 < SPEED[MIDS] * 1.1 < SPEED[HIGHS] * 0.9
    )


def test_a_packet_goes_down_the_chain_and_leaves_at_the_end_of_the_wall() -> None:
    effect = make(RoomPackets, COUNT)
    frame(effect, FakeAudio(beat=True, lows=0.9))
    seen = []
    for _ in range(8 * FPS):
        frame(effect, SILENCE if False else FakeAudio(lows=0.5, mids=0.5, highs=0.5))
        seen.append(float(effect._position[0]) if len(effect._position) else None)
        if not len(effect._position):
            break
    positions = [value for value in seen if value is not None]
    assert positions == sorted(positions)
    assert positions[-1] > 0.9
    assert seen[-1] is None, "a packet is dropped once it is past the end"


def test_a_device_flashes_as_a_packet_reaches_it() -> None:
    effect = plain(make(RoomPackets, COUNT))
    fans = effect._entry[2]
    frame(effect, FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    effect._position = np.array([fans - 0.001])
    effect._speed = np.array([0.3])
    effect._band = np.array([LOWS])
    before = frame(effect, FakeAudio(lows=0.5, mids=0.5, highs=0.5))[STAGE == 2].mean()
    assert effect._arrived[2] == pytest.approx(1.0, abs=0.2)
    # The fans are lit, and more than the RAM ahead of the packet that has not reached it
    ram = frame(effect, FakeAudio(lows=0.5, mids=0.5, highs=0.5))[STAGE == 4].mean()
    assert before > 3 * ram


def test_only_so_many_packets_are_on_their_way_at_once() -> None:
    effect = make(RoomPackets, COUNT, packets=6)
    for index in range(2 * FPS):
        frame(effect, FakeAudio(beat=True, lows=0.9, mids=0.9, highs=0.9, onset=True))
        assert len(effect._position) <= 6


def test_a_longer_packet_lights_more_of_the_chain() -> None:
    def lit(length: float) -> int:
        effect = plain(make(RoomPackets, COUNT, length=length))
        frame(effect, FakeAudio(beat=True, lows=0.9))
        effect._position = np.array([0.5])
        effect._band = np.array([MIDS])
        effect._speed = np.array([0.0])
        pixels = frame(effect, FakeAudio(lows=0.5, mids=0.5, highs=0.5))
        return int((pixels.max(axis=1) > 60).sum())

    assert lit(0.3) > lit(0.03) + 25


def test_the_cables_glow_faintly_between_the_packets() -> None:
    effect = plain(make(RoomPackets, COUNT))
    pixels = play(effect, 0.3, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    assert 5 < pixels.min() < 30


def test_the_packets_stand_still_when_the_music_stops() -> None:
    effect = make(RoomPackets, COUNT)
    play(effect, 0.6)
    play(effect, 4.0, audio=SILENCE)
    # A packet on its way, with the music long gone
    effect._position = np.array([0.1])
    effect._speed = np.array([0.4])
    effect._band = np.array([LOWS])
    play(effect, 2.0, audio=SILENCE)
    assert effect._position[0] == pytest.approx(0.1, abs=2e-3)


# ---- the solar system --------------------------------------------------------------------


def test_the_planets_are_spread_from_the_pc_outward_each_with_a_band() -> None:
    effect = make(RoomSolarSystem, COUNT, planets=5)
    assert len(effect._radius) == 5
    assert (np.diff(effect._radius) > 0).all()
    assert effect._band.tolist() == [0, 1, 2, 0, 1]
    # The outer ones turn slower, and the neighbours the other way round
    assert (np.diff(np.abs(effect._rate)) < 0).all()
    assert np.sign(effect._rate).tolist() == [1, -1, 1, -1, 1]


def test_the_planets_go_round_the_pc_and_the_moons_go_round_the_planets_faster() -> (
    None
):
    effect = make(RoomSolarSystem, COUNT)
    planets, moons = effect._turn.copy(), effect._moon.copy()
    play(effect, 1.0)
    turned = effect._turn - planets
    assert np.allclose(turned, effect._rate * 1.0, rtol=0.05)
    assert np.allclose(effect._moon - moons, turned * MOON_TURNS, rtol=0.05)


def test_a_planet_lights_the_leds_round_it_and_not_the_far_ones() -> None:
    effect = plain(make(RoomSolarSystem, COUNT, planets=2))
    effect._rate[:] = 0.0
    # The outer planet is put right on a LED of the fans
    target = int(np.flatnonzero(STAGE == 2)[10])
    hub = effect.hub
    effect._radius[1] = float(
        np.hypot(effect.x[target] - hub[0], effect.y[target] - hub[1])
    )
    effect._turn[1] = float(
        np.arctan2(effect.y[target] - hub[1], effect.x[target] - hub[0])
    )
    pixels = play(effect, 0.1, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    assert pixels[target].max() > 200
    distance = np.hypot(effect.x - effect.x[target], effect.y - effect.y[target])
    # (far from the planet, the moon, the sun and the orbits too)
    near_orbit = (
        np.min(np.abs(effect._from_sun[:, None] - effect._radius[None, :]), axis=1)
        < 0.1
    )
    far = (distance > 0.3) & (effect._from_sun > 0.25) & ~near_orbit
    assert far.sum() > 20
    assert pixels[far].mean() < 20


def test_a_hit_of_its_band_makes_its_planet_flare() -> None:
    effect = plain(make(RoomSolarSystem, COUNT, planets=3))
    effect._rate[:] = 0.0
    # The first planet (the bass's) sits on a LED of the keyboard
    target = 40
    hub = effect.hub
    effect._radius[0] = float(
        np.hypot(effect.x[target] - hub[0], effect.y[target] - hub[1])
    )
    effect._turn[0] = float(
        np.arctan2(effect.y[target] - hub[1], effect.x[target] - hub[0])
    )
    # A LED a bit away from it: out of reach of the planet at rest, within reach of a flare
    distance = np.hypot(effect.x - effect.x[target], effect.y - effect.y[target])
    away = int(
        np.flatnonzero(
            (distance > 0.12) & (distance < 0.15) & (effect._from_sun > 0.3)
        )[0]
    )
    effect.pulse[:] = 0.0
    rest = effect.draw(0.0)[away].max()
    effect.pulse[LOWS] = 1.0
    flared = effect.draw(0.0)[away].max()
    assert flared > rest + 60
    # A hit of another band does not flare it
    effect.pulse[:] = 0.0
    effect.pulse[HIGHS] = 1.0
    assert effect.draw(0.0)[away].max() < rest + 20


def test_the_sun_swells_with_every_kick() -> None:
    effect = plain(make(RoomSolarSystem, COUNT))
    play(effect, 1.0, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    sun = effect._from_sun < 0.1
    # (in a quiet moment, so that the sun is not at its brightest already)
    effect.energy = 0.0
    effect.kick = 0.0
    quiet = effect.draw(0.0)[sun].mean()
    effect.kick = 1.0
    assert effect.draw(0.0)[sun].mean() > quiet + 15


def test_the_solar_system_stands_still_when_the_music_stops() -> None:
    effect = make(RoomSolarSystem, COUNT)
    play(effect, 1.0)
    play(effect, 4.0, audio=SILENCE)
    turn = effect._turn.copy()
    play(effect, 2.0, audio=SILENCE)
    assert np.allclose(effect._turn, turn, atol=2e-3)


def test_the_speed_sends_the_planets_round_faster() -> None:
    def turned(speed: float) -> float:
        effect = make(RoomSolarSystem, COUNT, speed=speed)
        before = effect._turn.copy()
        play(effect, 2.0)
        return float(np.abs(effect._turn - before).mean())

    assert turned(3.0) == pytest.approx(6 * turned(0.5), rel=0.1)


# ---- the ballad --------------------------------------------------------------------------


def test_the_flames_are_spread_over_the_whole_room() -> None:
    effect = make(RoomBallad, COUNT, lights=24)
    assert effect._home.shape == (2, 24)
    x, y = effect._home
    assert ROOM.x.min() - 0.05 <= x.min() and x.max() <= ROOM.x.max() + 0.05
    # Some in the first third of the room, some in the last, some low, some high
    assert (x < 0.35).any() and (x > 0.7).any()
    low, high = np.percentile(y, [20, 80])
    assert high - low > 0.15


def test_the_flames_sway_with_the_beat_and_come_back_after_their_turn() -> None:
    effect = plain(make(RoomBallad, COUNT, lights=4))
    play(effect, 0.3, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    sway = float(effect._sway[0])

    def middle(beats: float) -> float:
        """Where across the room the first flame's light is, when the beat clock says so."""
        effect.cycle = beats
        pixels = effect.draw(0.0)
        x, y = effect._home[:, 0]
        near = (np.abs(effect.x - x) < 0.2) & (np.abs(effect.y - y) < 0.25)
        weight = np.clip(pixels[near].max(axis=1) - 40, 0, None)
        return float((effect.x[near] * weight).sum() / weight.sum())

    # A quarter of the sway's beats puts the flame at one end of its swing, three quarters at the other
    right = middle(SWAY_BEATS * (0.25 - sway))
    left = middle(SWAY_BEATS * (0.75 - sway))
    assert right > left + 0.02
    # After a whole turn of the sway they are where they were
    assert middle(SWAY_BEATS * (0.25 - sway) + SWAY_BEATS) == pytest.approx(right)


def test_the_flames_flicker() -> None:
    effect = plain(make(RoomBallad, COUNT, lights=4))
    play(effect, 1.0, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    # The same beat, the same music, a moment apart: only the flicker differs
    effect.clock = 0.0
    first = effect.draw(0.0)
    effect.clock = 0.17
    second = effect.draw(0.0)
    assert np.abs(first - second).max() > 5


def test_the_flames_burn_brighter_the_louder_the_music_is_for_its_own_peak() -> None:
    effect = plain(make(RoomBallad, COUNT))
    play(effect, 6.0, audio=lambda i: FakeAudio(lows=0.9, mids=0.9, highs=0.9))
    loud = np.mean(
        [
            frame(effect, FakeAudio(lows=0.9, mids=0.9, highs=0.9)).mean()
            for _ in range(60)
        ]
    )
    play(effect, 4.0, audio=lambda i: FakeAudio(lows=0.15, mids=0.15, highs=0.15))
    soft = np.mean(
        [
            frame(effect, FakeAudio(lows=0.15, mids=0.15, highs=0.15)).mean()
            for _ in range(60)
        ]
    )
    assert loud > 1.3 * soft


def test_the_flames_are_warm_and_use_the_start_of_the_gradient() -> None:
    effect = make(RoomBallad, COUNT, gradient=RED_TO_BLUE)
    pixels = play(effect, 1.0, audio=FakeAudio(lows=0.7, mids=0.7, highs=0.7))
    lit = pixels.max(axis=1) > 30
    assert lit.any()
    assert pixels[lit, 0].mean() > 2.5 * pixels[lit, 2].mean()


def test_the_whole_room_glows_faintly_even_between_the_flames() -> None:
    effect = plain(make(RoomBallad, COUNT, lights=4))
    pixels = play(effect, 1.0, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))
    assert pixels.min() > 15


def test_the_flames_rise_a_little_with_each_kick() -> None:
    effect = plain(make(RoomBallad, COUNT, lights=4))
    play(effect, 1.0, audio=FakeAudio(lows=0.5, mids=0.5, highs=0.5))

    def height() -> float:
        """How high up the light of the first flame is, as its middle."""
        sway = np.sin(2 * np.pi * (effect.cycle / SWAY_BEATS + effect._sway[0]))
        x, y = effect._home[0, 0] + 0.05 * sway, effect._home[1, 0]
        pixels = effect.draw(0.0)
        near = (np.abs(effect.x - x) < 0.06) & (np.abs(effect.y - y) < 0.25)
        weight = np.clip(pixels[near].max(axis=1) - 30, 0, None)
        return float((effect.y[near] * weight).sum() / weight.sum())

    effect.kick = 0.0
    resting = height()
    effect.kick = 1.0
    # (the LEDs are few: the middle of the light moves by a part of the lift)
    assert height() > resting + 0.003


def test_the_ballad_stands_still_when_the_music_stops() -> None:
    effect = plain(make(RoomBallad, COUNT))
    play(effect, 3.0)
    play(effect, 4.0, audio=SILENCE)
    quiet = np.array([frame(effect, SILENCE).copy() for _ in range(2 * FPS)])
    assert quiet.max() < 0.08 * 255
    assert np.abs(np.diff(quiet, axis=0)).mean() < 0.3


def test_every_new_effect_names_itself_for_the_room() -> None:
    for cls in (RoomFireflies, RoomRace, RoomPackets, RoomSolarSystem, RoomBallad):
        assert cls.NAME.startswith("Room ")
        assert cls.ROOM
    assert room_layout(COUNT).wall.sum() == WALL.sum()
