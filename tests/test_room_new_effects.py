"""Five more Room effects: fireflies, a race, packets, a solar system and a ballad."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from ledfx.effects.room_fireflies import RoomFireflies
from tests.test_custom_effects import FPS, FakeAudio, frame
from tests.test_room_effects import COUNT, make, plain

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


# ---- packets -----------------------------------------------------------------------------


# ---- the solar system --------------------------------------------------------------------


# ---- the ballad --------------------------------------------------------------------------
