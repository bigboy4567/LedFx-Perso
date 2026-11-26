"""The PC scenes this fork used to build are dropped from the config at start."""

from __future__ import annotations

from tests.test_scenes_action_field import _build_scenes_manager


def scene(name: str, tags: str | None) -> dict[str, object]:
    return {"name": name, "scene_tags": tags, "virtuals": {}}


def test_the_retired_pc_scenes_are_dropped() -> None:
    manager, ledfx = _build_scenes_manager(
        {
            "pc-feu": scene("PC · Feu", "PC"),
            "pc-retour": scene("↩ Revenir à avant", "PC"),
            "movie-night": scene("Movie night", None),
        },
        {},
    )
    assert manager.drop_retired() == ["pc-feu", "pc-retour"]
    assert set(ledfx.config.scenes) == {"movie-night"}
    # Once gone, there is nothing left to drop
    assert manager.drop_retired() == []


def test_a_scene_of_the_users_own_with_a_retired_id_stays() -> None:
    manager, ledfx = _build_scenes_manager({"pc-feu": scene("PC feu", None)}, {})
    assert manager.drop_retired() == []
    assert set(ledfx.config.scenes) == {"pc-feu"}
