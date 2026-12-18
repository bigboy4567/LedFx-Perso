"""The room simulator: where every LED of the room is, and what color it shows now.

The page's simulator (see ledfx_frontend/static/js/room-sim.v1.js) asks for the layout once,
then opens a socket on the same address and is sent each frame of the room virtual, at full
resolution (the previews of the page are shrunk to a few dozen LEDs). The devices can be
moved there to match the setup: PUT the offsets of the moved ones, and every Room effect
takes the places of the LEDs from the new layout (the offsets are kept in the config
directory, see ledfx.room).
"""

import asyncio
import logging

import numpy as np
from aiohttp import web
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from ledfx.api import RestEndpoint
from ledfx.effects.utils.corsair import (
    MOVABLE,
    OFFSET_LIMITS,
    RIGS,
    ROOM_HEIGHT,
    device_offsets,
    room_layout,
    set_device_offsets,
)
from ledfx.events import Event
from ledfx.room import save_room_layout

_LOGGER = logging.getLogger(__name__)

# Frames a second sent to the page, and the biggest message it may send (it sends none)
FRAMES_PER_SECOND = 30
MAX_MESSAGE = 1024
# How each kind of device is called on the page
DEVICE_NAMES = {
    "keyboard": "Clavier",
    "mat": "Tapis + souris",
    "fans": "Ventilos",
    "aio": "AIO",
    "ram": "RAM",
    "wall": "Mur",
    "bed": "Sous le lit",
    "strip": "Bande",
}
PLACES = 4


class RoomLayout(BaseModel):
    """Where the moved devices are: how far from their place (right, up), in desk widths;
    the devices left out are in their place."""

    model_config = ConfigDict(extra="forbid")
    offsets: dict[str, tuple[float, float]]

    @field_validator("offsets")
    @classmethod
    def only_the_devices_of_the_room(
        cls, offsets: dict[str, tuple[float, float]]
    ) -> dict[str, tuple[float, float]]:
        unknown = sorted(set(offsets) - set(MOVABLE))
        if unknown:
            raise ValueError(f"not devices of the room: {', '.join(unknown)}")
        return offsets


class RoomEndpoint(RestEndpoint):
    ENDPOINT_PATH = "/api/room"

    async def put(self, body: object) -> web.Response:
        """Move the devices: the offsets of the moved ones, none to put them all back."""
        try:
            layout = RoomLayout.model_validate(body)
        except ValidationError as error:
            return await self.validation_error(error)
        set_device_offsets(layout.offsets)
        try:
            save_room_layout(self._ledfx.config_dir, device_offsets())
        except OSError as error:
            _LOGGER.warning("Cannot keep the room layout: %s", error)
            return await self.internal_error(
                "The devices were moved, but this could not be saved"
            )
        return await self.bare_request_success(self.describe())

    async def get(self, request: web.Request) -> web.StreamResponse:
        """The room's layout, or the stream of its frames on a websocket upgrade."""
        socket = web.WebSocketResponse(heartbeat=10, max_msg_size=MAX_MESSAGE)
        if not socket.can_prepare(request).ok:
            return await self.bare_request_success(self.describe())
        await socket.prepare(request)
        room = self._ledfx.virtuals.room_virtual()
        if room is None:
            await socket.close()
            return socket
        await self.stream(socket, room.id)
        return socket

    def describe(self) -> dict[str, object]:
        """Where each LED is (x across the desk, y up the room, both in desk widths), which
        device it is on and whether it is the wall's, for the room virtual; with no room
        virtual, nothing."""
        room = self._ledfx.virtuals.room_virtual()
        if room is None:
            return {"virtual_id": None}
        count = room.pixel_count
        layout = room_layout(count)
        devices = RIGS.get(count) or (("strip", count),)
        first = 0
        listed = []
        for kind, size in devices:
            listed.append(
                {
                    "kind": kind,
                    "name": DEVICE_NAMES.get(kind, kind),
                    "first": first,
                    "count": size,
                }
            )
            first += size
        effect = room.active_effect
        return {
            "virtual_id": room.id,
            "name": room.name,
            "pixels": count,
            "effect": getattr(effect, "type", None),
            "devices": listed,
            # How far each device was moved from its place, and how far one may be
            "offsets": {
                device["kind"]: list(device_offsets().get(device["kind"], (0.0, 0.0)))
                for device in listed
            },
            "limits": list(OFFSET_LIMITS),
            "x": np.round(layout.x, PLACES).tolist(),
            "y": np.round(layout.height * ROOM_HEIGHT, PLACES).tolist(),
            "wall": layout.wall.astype(int).tolist(),
        }

    async def stream(self, socket: web.WebSocketResponse, virtual_id: str) -> None:
        """Send the newest frame of the virtual, as the bytes of its RGB colors, as long as
        the page stays connected."""
        latest: dict[str, object] = {"pixels": None, "sent": None}

        def keep(event: Event) -> None:
            latest["pixels"] = event.pixels

        remove = self._ledfx.events.add_listener(
            keep, Event.VIRTUAL_UPDATE, {"virtual_id": virtual_id}
        )
        sender = asyncio.create_task(self._send(socket, latest))
        try:
            # Nothing is expected of the page: reading is how its closing is noticed
            async for _ in socket:
                pass
        finally:
            remove()
            sender.cancel()

    async def _send(
        self, socket: web.WebSocketResponse, latest: dict[str, object]
    ) -> None:
        while not socket.closed:
            await asyncio.sleep(1 / FRAMES_PER_SECOND)
            pixels = latest["pixels"]
            if pixels is None or pixels is latest["sent"]:
                continue
            latest["sent"] = pixels
            frame = np.clip(np.asarray(pixels), 0, 255).astype(np.uint8)
            try:
                await socket.send_bytes(frame.tobytes())
            except ConnectionError:
                return
