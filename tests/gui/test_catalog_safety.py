"""GUI catalog-boundary safety tests."""

from __future__ import annotations

import pytest

from kokertechdfs.ui.main_window import _sanitize_catalog

pytestmark = [pytest.mark.gui]


def test_sanitize_catalog_removes_json_filename_phantoms() -> None:
    catalog = {
        "modules": [
            {
                "id": "export",
                "label": "Export",
                "actions": [
                    {"id": "export.json", "label": "Json"},
                    {"id": "case.export", "label": "Export case"},
                ],
            },
            {
                "id": "empty-phantom",
                "label": "Phantom",
                "actions": [{"id": "manifest.json", "label": "Manifest"}],
            },
        ]
    }

    cleaned = _sanitize_catalog(catalog)

    assert [module["id"] for module in cleaned["modules"]] == ["export"]
    assert [action["id"] for action in cleaned["modules"][0]["actions"]] == ["case.export"]


def test_sanitize_catalog_does_not_mutate_input() -> None:
    catalog = {"modules": [{"id": "case", "actions": [{"id": "case.export", "label": "Export"}]}]}

    cleaned = _sanitize_catalog(catalog)

    assert cleaned is not catalog
    assert cleaned["modules"] is not catalog["modules"]
    assert cleaned["modules"][0] is not catalog["modules"][0]
    assert catalog["modules"][0]["actions"][0]["id"] == "case.export"
