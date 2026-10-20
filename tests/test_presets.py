"""Tests for project preset catalog filtering."""

from __future__ import annotations

from kokertechdfs.presets import (
    PROJECT_PRESETS,
    UNIVERSAL_CATALOG,
    filter_catalog,
    get_preset,
)

_MODULES = [
    {"id": "credentials", "label": "Credentials", "actions": []},
    {"id": "apk", "label": "APK", "actions": []},
    {"id": "network", "label": "Network", "actions": []},
    {"id": "hidden", "label": "Hidden", "hidden": True, "actions": []},
    {"id": "future", "label": "Future", "actions": []},
]


def test_universal_catalog_is_first_and_includes_all_public_modules():
    assert PROJECT_PRESETS[0] == UNIVERSAL_CATALOG
    result = filter_catalog({"modules": _MODULES}, UNIVERSAL_CATALOG)
    assert [module["id"] for module in result["modules"]] == [
        "credentials",
        "apk",
        "network",
        "future",
    ]


def test_focused_preset_filters_without_mutating_source_catalog():
    preset = get_preset("apk-analysis")
    source = {"modules": list(_MODULES), "metadata": {"source": "engine"}}
    result = filter_catalog(source, preset)
    assert [module["id"] for module in result["modules"]] == ["apk"]
    assert [module["id"] for module in source["modules"]] == [
        "credentials",
        "apk",
        "network",
        "hidden",
        "future",
    ]
    assert result["metadata"] is source["metadata"]


def test_unknown_preset_has_clear_error():
    try:
        get_preset("does-not-exist")
    except KeyError as exc:
        assert "Unknown project preset" in str(exc)
    else:
        raise AssertionError("unknown preset did not fail")


def test_documented_presets_have_unique_ids_and_descriptions():
    ids = [preset.id for preset in PROJECT_PRESETS]
    assert len(ids) == len(set(ids))
    assert all(preset.name and preset.description for preset in PROJECT_PRESETS)
