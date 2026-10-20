"""GUI badge text must understand the shared (Rust) capability vocabulary."""

from __future__ import annotations

import pytest

from dfs_headless_cli.action_capability_catalog import CAPABILITY_STATUSES
from kokertechdfs.ui.module_card import _aggregate_capability, _badge_label

pytestmark = pytest.mark.gui


def test_every_catalog_status_has_badge_text_and_style() -> None:
    from kokertechdfs.ui.module_card import _BADGE_STYLES

    for status in CAPABILITY_STATUSES:
        assert _badge_label(status) != status.upper(), f"no label for {status}"
        assert status in _BADGE_STYLES, f"no badge style for {status}"


def test_aggregation_prefers_the_lowest_claim() -> None:
    actions = [
        {"capability": {"status": "functional"}},
        {"capability": {"status": "best-effort"}},
    ]
    assert _aggregate_capability(actions) == "best-effort"


def test_aggregation_handles_legacy_exploit_claims() -> None:
    actions = [
        {"capability": {"status": "functional"}},
        {"capability": {"status": "poc-only"}},
    ]
    assert _aggregate_capability(actions) == "poc-only"
