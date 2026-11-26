"""The room: the desk's Corsair gear and the led du mur, run together by the Room effects.

A Room effect lights every device at once, so choosing one on any virtual made of room
devices runs it on the room virtual instead (see Virtuals.set_effect), the one virtual
that holds all of them.
"""

from typing import Any

# The room virtual's name; an existing virtual with the same segments is used as it is
ROOM_NAME = "Bureau + led du mur"
ROOM_ICON = "mdi:led-strip-variant"
# The room's devices, in the order of the room layout (the gear, then the wall): the
# keyboard, the mat and mouse, the fans, the pump, the RAM, then the led du mur above
# the PC (see ledfx.effects.utils.corsair.RIGS)
ROOM_DEVICES = ("clavier", "tapis-souris", "ventilos", "aio", "ram", "led-du-mur")

# The Room effects this fork removed on 2026-11-26. A config that still names one has it
# forgotten at start-up (see Virtuals.drop_retired_effects) instead of warning about it at
# every start. An effect put back must come off this list, or it is forgotten again.
RETIRED_ROOM_EFFECTS = frozenset(
    f"room_{name}"
    for name in (  # noqa: SIM905
        "arcs aurora barcode binary crt datamosh defrag dissolve domino drum_kit echo "
        "fireworks flip_dots harp heartbeat inferno kaleidoscope lava matrix nebula "
        "neon_sign ocean orchestra pacman pendulum piano_roll pixelate plasma radar rain "
        "ripples roulette scanner scope shake slots snake sorting spectrogram "
        "spectrum_bars stack storm strobe_cascade strobe_lab target thermal triband wipes"
    ).split()
)


def is_room_effect(effect_class: Any) -> bool:
    """Whether an effect is meant for the whole room (ROOM = True on its class)."""
    return bool(getattr(effect_class, "ROOM", False))
