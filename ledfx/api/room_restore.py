"""Putting back what a Room effect silenced.

A Room effect lights every device of the room at once, so the other virtuals of those devices
(the keyboard's own effect, the fans', the wall's...) are paused, their effect and settings
kept. The page asks here which virtuals were silenced (GET) and puts them back on request
(POST: the Room effect stops and each of them plays again).
"""

from ledfx.api import RestEndpoint


class RoomRestoreEndpoint(RestEndpoint):
    ENDPOINT_PATH = "/api/room/restore"

    async def get(self):
        """The virtuals a Room effect silenced, each with the effect it would play again."""
        return await self.bare_request_success(self.describe())

    async def post(self):
        """Stop the Room effect and have each silenced virtual play its effect again."""
        virtuals = self._ledfx.virtuals
        result = virtuals.restore_room_virtuals()
        return await self.bare_request_success(
            {
                "restored": [
                    {"virtual_id": virtual_id, "name": virtuals.get(virtual_id).name}
                    for virtual_id in result.restored
                ],
                "skipped": [
                    {"virtual_id": virtual_id, "reason": reason}
                    for virtual_id, reason in result.skipped.items()
                ],
            }
        )

    def describe(self) -> dict[str, object]:
        return {
            "paused": [
                {
                    "virtual_id": virtual.id,
                    "name": virtual.name,
                    "effect": virtual.active_effect.type,
                    "effect_name": virtual.active_effect.NAME,
                }
                for virtual in self._ledfx.virtuals.silenced_in_room()
            ]
        }
