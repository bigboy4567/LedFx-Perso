import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, mix_white

# How fast a packet of each band travels (the length of the chain of devices a second), and how
# long it is next to the length setting: the bass sends big slow ones, the treble small fast ones
SPEED = {LOWS: 0.3, MIDS: 0.5, HIGHS: 0.75}
SIZE = {LOWS: 1.5, MIDS: 1.0, HIGHS: 0.6}
# A device flashes this brightly as a packet reaches it, and the flash fades this fast
ARRIVAL = 0.5
ARRIVAL_FADE = 5.0
# The cables glow this much between the packets
CABLE = 0.05


class RoomPackets(RoomEffect):
    """Packets of data travel along the chain of devices, from the keyboard to the mat, the
    fans, the pump, the RAM and on up the wall, as a network would carry them. Each beat of
    the bass sends a big slow packet, each hit of the mids a medium one and each hit of the
    highs a small fast one, each in its own color; every device flashes as a packet reaches
    it, and the cables between them glow faintly."""

    NAME = "Room Packets"

    class Config(RoomEffect.Config):
        length: CoercedFloat = Field(
            0.1,
            description="How long a packet is, as a share of the whole chain",
            ge=0.03,
            le=0.3,
        )
        packets: CoercedInt = Field(
            20,
            description="How many packets can be on their way at once",
            ge=4,
            le=64,
        )

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        self._position: FloatArray = np.zeros(0)
        self._speed: FloatArray = np.zeros(0)
        self._band = np.zeros(0, dtype=int)
        # Where each device's LEDs begin along the chain: a packet arrives there
        stages = int(self.stage.max()) + 1
        self._entry = np.array(
            [self.path[self.stage == stage].min() for stage in range(stages)]
        )
        self._arrived = np.zeros(stages)

    def send(self, band: int) -> None:
        """Send a packet, from the start of the chain, if there is room for one."""
        if len(self._position) >= self.config.packets:
            return
        jitter = 0.9 + 0.2 * float(self._rng.random())
        self._position = np.append(self._position, -1e-9)
        self._speed = np.append(self._speed, SPEED[band] * jitter)
        self._band = np.append(self._band, band)

    @override
    def draw(self, dt: float) -> FloatArray:
        if self.on_beat:
            self.send(LOWS)
        if self.hits[MIDS]:
            self.send(MIDS)
        if self.hits[HIGHS] or self.on_hit:
            self.send(HIGHS)
        before = self._position.copy()
        self._position = self._position + self._speed * dt * self.alive
        # A device flashes when a packet's head crosses where it begins
        for stage, entry in enumerate(self._entry):
            if ((before < entry) & (self._position >= entry)).any():
                self._arrived[stage] = 1.0
        self._arrived *= float(np.exp(-dt * ARRIVAL_FADE))
        length = float(self.config.length)
        sizes = np.array([SIZE[band] for band in self._band]) * length
        gone = self._position - sizes > 1.0
        if gone.any():
            keep = ~gone
            self._position, self._speed = self._position[keep], self._speed[keep]
            self._band, sizes = self._band[keep], sizes[keep]
        frame = self.color(self.path) * CABLE
        for position, size, band in zip(self._position, sizes, self._band, strict=True):
            behind = position - self.path
            body = np.where(
                (behind >= 0) & (behind < size), (1 - behind / size) ** 2, 0.0
            )
            head = (behind >= 0) & (behind < 0.012)
            color = self.hue(0.12 + 0.38 * band / 2)
            frame = frame + color * body[:, None]
            frame = frame + mix_white(color * head[:, None], 0.6 * head) * 0.4
        arrival = self._arrived[self.stage] * ARRIVAL
        return np.clip(frame, 0, 255) + self.color(self.path) * arrival[:, None]
