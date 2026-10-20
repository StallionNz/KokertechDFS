"""Every surface must make the same maturity claim for the same action.

The registry used to derive claims from its own exploit heuristic and leave
everything else unclassified — which the GUI rendered as "implemented-live"
while the TUI and `docs/MODULES_REFERENCE.md` said "best-effort".  The claim now
comes from one generated table; these tests keep it that way.
"""

from __future__ import annotations

from dfs_headless_cli.action_capability_catalog import (
    ACTION_CAPABILITIES,
    CAPABILITY_STATUSES,
)
from dfs_headless_cli.actions.registry import _capability_for_action


def test_every_catalog_entry_reaches_the_registry_unchanged() -> None:
    mismatched = {
        action_id: (entry["status"], _capability_for_action(action_id))
        for action_id, entry in ACTION_CAPABILITIES.items()
        if _capability_for_action(action_id) is None
        or _capability_for_action(action_id).status != entry["status"]
    }
    assert mismatched == {}


def test_catalog_requirements_and_notes_survive() -> None:
    action_id = sorted(ACTION_CAPABILITIES)[0]
    entry = ACTION_CAPABILITIES[action_id]
    claim = _capability_for_action(action_id)
    assert claim is not None
    assert claim.requirements == entry["requirements"]
    assert claim.notes == entry["notes"]


def test_every_status_is_a_declared_vocabulary_word() -> None:
    assert CAPABILITY_STATUSES, "the catalogue declares no statuses"
    used = {entry["status"] for entry in ACTION_CAPABILITIES.values()}
    assert used <= set(CAPABILITY_STATUSES)


def test_unknown_actions_still_have_no_claim() -> None:
    assert _capability_for_action("not.an.action") is None
