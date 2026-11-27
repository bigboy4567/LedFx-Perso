"""openapi/ledfx-v2.json is the spec this code builds.

Only the canonical environment sets LEDFX_CANONICAL_SPEC=1: Linux, Python
3.12, every extra (the CI openapi job). Elsewhere optional plugins may be
missing, and the build is then a subset of the committed spec.
"""

import json
import os
from pathlib import Path

import pytest

from ledfx.api.v2.core.registry import build_standalone_spec

COMMITTED = Path(__file__).resolve().parents[2] / "openapi" / "ledfx-v2.json"

canonical_only = pytest.mark.skipif(
    os.environ.get("LEDFX_CANONICAL_SPEC") != "1",
    reason="the committed spec is generated on Linux, Python 3.12, all extras "
    "(the CI openapi job sets LEDFX_CANONICAL_SPEC=1)",
)


@canonical_only
def test_committed_spec_is_current() -> None:
    committed = json.loads(COMMITTED.read_text(encoding="utf-8"))
    built = json.loads(json.dumps(build_standalone_spec()))
    assert built == committed, (
        "openapi/ledfx-v2.json is stale: run "
        "`uv run ledfx --dump-openapi openapi/ledfx-v2.json` "
        "(Linux, Python 3.12, uv sync --all-extras --dev). "
        "info.version is API_VERSION in ledfx/api/v2/core/app.py: bump it by hand "
        "when the contract changes."
    )


# The spec-size budget: first set to twice the first measured size,
# rounded up to the next 100 KB. Raise it deliberately, with the reason in the PR.
# Raised to 800 KB with the virtuals routes (367 KB measured): every effect type
# adds an EffectConfig_<type> and an EffectState_<type> component (63 each).
# Raised to 1.3 MB with the effect routes (1.06 MB measured, 34 KB gzipped;
# 1.11 MB, 36 KB gzipped, with the tools routes): open responses split shared
# models into -Input/-Output (#2039), and their PATCH copies aren't reused yet
# (#2025).
# Raised to 2.2 MB with the 63 local Custom effects (1.91 MB measured): each
# effect type adds its own config and state components, 12 to 14 KB apiece.
# Raised to 2.8 MB with the 62 Corsair effects (2.64 MB measured), then to 3.7 MB
# with 75 more (3.48 MB measured), then to 5 MB with 100 more (4.58 MB measured),
# and back to 3.7 MB once 88 of them were removed (3.40 MB measured), then to 4.1 MB
# with the 23 Room effects (3.79 MB measured), then to 4.6 MB with 20 more (4.02 MB
# measured), and back to 3.7 MB once 48 Room effects were removed (3.69 MB measured),
# then to 4.1 MB with the three gradient settings added to the 100 effects with no
# gradient of their own, and the speed of the Room effects (4.01 MB measured), then to
# 4.6 MB with the 15 variants of Room Sections (4.33 MB measured).
SPEC_BUDGET_BYTES = 4_600_000


def test_committed_spec_size_within_budget() -> None:
    size = COMMITTED.stat().st_size
    assert size <= SPEC_BUDGET_BYTES, (
        f"openapi/ledfx-v2.json is {size} bytes, over the {SPEC_BUDGET_BYTES}-byte "
        "budget; check for duplicated components before raising it"
    )
