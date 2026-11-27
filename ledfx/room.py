"""The room: the desk's Corsair gear and the led du mur, run together by the Room effects.

A Room effect lights every device at once, so choosing one on any virtual made of room
devices runs it on the room virtual instead (see Virtuals.set_effect), the one virtual
that holds all of them.
"""

import json
import logging
import os
from collections.abc import Mapping, Sequence
from typing import Any

_LOGGER = logging.getLogger(__name__)

# The room virtual's name; an existing virtual with the same segments is used as it is
ROOM_NAME = "Bureau + led du mur"
ROOM_ICON = "mdi:led-strip-variant"
# The room's devices, in the order of the room layout (the gear, then the wall): the
# keyboard, the mat and mouse, the fans, the pump, the RAM, then the led du mur above
# the PC (see ledfx.effects.utils.corsair.RIGS)
ROOM_DEVICES = ("clavier", "tapis-souris", "ventilos", "aio", "ram", "led-du-mur")

# The Room effects this fork removed on 2026-11-26 (the last, ambilight, because it took too
# much of the PC to watch the screen). A config that still names one has it
# forgotten at start-up (see Virtuals.drop_retired_effects) instead of warning about it at
# every start. An effect put back must come off this list, or it is forgotten again.
RETIRED_ROOM_EFFECTS = frozenset(
    f"room_{name}"
    for name in (  # noqa: SIM905
        "arcs aurora barcode binary crt datamosh defrag dissolve domino drum_kit echo "
        "fireworks flip_dots harp heartbeat inferno kaleidoscope lava matrix nebula "
        "neon_sign ocean orchestra pacman pendulum piano_roll pixelate plasma radar rain "
        "ripples roulette scanner scope shake slots snake sorting spectrogram "
        "spectrum_bars stack storm strobe_cascade strobe_lab target thermal triband wipes "
        "ambilight"
    ).split()
)


def is_room_effect(effect_class: Any) -> bool:
    """Whether an effect is meant for the whole room (ROOM = True on its class)."""
    return bool(getattr(effect_class, "ROOM", False))


# Where the devices of the room are put, as the simulator saves it (in the config directory)
ROOM_LAYOUT_FILE = "room_layout.json"


def load_room_layout(config_dir: str) -> None:
    """Put the devices of the room where they were moved to in the simulator, if they were:
    the Room effects take the places of the LEDs from there. Without the file, or with one
    that cannot be read, the devices are where the layout puts them."""
    from ledfx.effects.utils.corsair import set_device_offsets

    path = os.path.join(config_dir, ROOM_LAYOUT_FILE)
    try:
        with open(path, encoding="utf-8") as saved:
            offsets = json.load(saved)["offsets"]
        set_device_offsets({kind: tuple(offset) for kind, offset in offsets.items()})
    except FileNotFoundError:
        return
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        _LOGGER.warning("Cannot read the room layout %s: %s", path, error)


def save_room_layout(config_dir: str, offsets: Mapping[str, Sequence[float]]) -> None:
    """Keep where the devices of the room are, for the next start. Raises OSError."""
    path = os.path.join(config_dir, ROOM_LAYOUT_FILE)
    if not offsets:
        if os.path.exists(path):
            os.remove(path)
        return
    wanted = {kind: list(offset) for kind, offset in offsets.items()}
    temporary = f"{path}.tmp"
    with open(temporary, "w", encoding="utf-8") as saved:
        json.dump({"offsets": wanted}, saved, indent=2)
    os.replace(temporary, path)
