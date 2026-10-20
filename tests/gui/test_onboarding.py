"""Tests for the first-run onboarding dialog."""

from __future__ import annotations

from pathlib import Path

import pytest

from kokertechdfs.ui.onboarding import (
    OnboardingDialog,
    mark_onboarding_completed,
    should_show_onboarding,
)

pytestmark = pytest.mark.gui


class TestOnboardingPersistence:
    """The onboarding flag is persisted in dfs.toml."""

    def test_shows_when_no_config(self, tmp_path: Path, monkeypatch) -> None:
        from kokertechdfs.ui import onboarding as onb_mod

        monkeypatch.setattr(onb_mod, "_config_path", lambda: tmp_path / "dfs.toml")
        assert should_show_onboarding(None) is True

    def test_shows_when_config_has_no_flag(self, tmp_path: Path, monkeypatch) -> None:
        from kokertechdfs.ui import onboarding as onb_mod

        monkeypatch.setattr(onb_mod, "_config_path", lambda: tmp_path / "dfs.toml")

        class FakeConfig:
            onboarding_completed = False

        class FakeLoaded:
            config = FakeConfig()

        assert should_show_onboarding(FakeLoaded()) is True

    def test_hides_when_flag_set(self, tmp_path: Path, monkeypatch) -> None:
        from kokertechdfs.ui import onboarding as onb_mod

        monkeypatch.setattr(onb_mod, "_config_path", lambda: tmp_path / "dfs.toml")

        class FakeConfig:
            onboarding_completed = True

        class FakeLoaded:
            config = FakeConfig()

        assert should_show_onboarding(FakeLoaded()) is False

    def test_mark_completed_writes_flag(self, tmp_path: Path, monkeypatch) -> None:
        from kokertechdfs.ui import onboarding as onb_mod

        monkeypatch.setattr(onb_mod, "_config_path", lambda: tmp_path / "dfs.toml")
        mark_onboarding_completed(None)
        text = (tmp_path / "dfs.toml").read_text(encoding="utf-8")
        assert "onboarding_completed = true" in text

    def test_mark_completed_updates_existing(self, tmp_path: Path, monkeypatch) -> None:
        from kokertechdfs.ui import onboarding as onb_mod

        config_file = tmp_path / "dfs.toml"
        config_file.write_text("onboarding_completed = false\n", encoding="utf-8")
        monkeypatch.setattr(onb_mod, "_config_path", lambda: config_file)
        mark_onboarding_completed(None)
        text = config_file.read_text(encoding="utf-8")
        assert "onboarding_completed = true" in text
        assert "false" not in text


class TestOnboardingDialog:
    """The dialog shows 5 pages and can be navigated."""

    def test_dialog_shows_first_page(self, qapp) -> None:
        dialog = OnboardingDialog()
        assert "Step 1 of 5" in dialog._counter.text()
        assert "Welcome" in dialog._title.text()
        dialog.close()

    def test_next_advances_page(self, qapp) -> None:
        dialog = OnboardingDialog()
        dialog._next_page()
        assert "Step 2 of 5" in dialog._counter.text()
        dialog.close()

    def test_prev_goes_back(self, qapp) -> None:
        dialog = OnboardingDialog()
        dialog._next_page()
        dialog._prev_page()
        assert "Step 1 of 5" in dialog._counter.text()
        dialog.close()

    def test_cannot_go_before_first_page(self, qapp) -> None:
        dialog = OnboardingDialog()
        dialog._prev_page()  # should be no-op
        assert "Step 1 of 5" in dialog._counter.text()
        dialog.close()

    def test_finish_on_last_page(self, qapp) -> None:
        dialog = OnboardingDialog()
        for _ in range(4):
            dialog._next_page()
        assert "Step 5 of 5" in dialog._counter.text()
        assert "10 Minutes" in dialog._title.text()
        dialog._next_page()  # should accept
        assert dialog.result() == dialog.DialogCode.Accepted
        dialog.close()

    def test_skip_rejects(self, qapp) -> None:
        dialog = OnboardingDialog()
        dialog.reject()
        assert dialog.result() == dialog.DialogCode.Rejected
        dialog.close()

    def test_accessible_names_present(self, qapp) -> None:
        dialog = OnboardingDialog()
        try:
            assert dialog._counter.accessibleName() == "Page counter"
            assert dialog._title.accessibleName() == "Page title"
            assert dialog._body.accessibleName() == "Page content"
            assert dialog._skip_button.accessibleName() == "Skip onboarding"
            assert dialog._prev_button.accessibleName() == "Previous page"
            assert dialog._next_button.accessibleName() == "Next page"
        finally:
            dialog.close()

    def test_finish_accessible_name_updates(self, qapp) -> None:
        dialog = OnboardingDialog()
        try:
            for _ in range(4):
                dialog._next_page()
            assert dialog._next_button.accessibleName() == "Finish onboarding"
        finally:
            dialog.close()


class TestQuickstartManualLink:
    """The quickstart page embeds a clickable link to docs/USER_MANUAL.md."""

    _QUICKSTART = 4

    def test_quickstart_renders_manual_link(self, qapp) -> None:
        dialog = OnboardingDialog()
        try:
            dialog._show_page(self._QUICKSTART)
            assert "Open the complete user manual" in dialog._body.toPlainText()
            assert '<a href="file:' in dialog._body.toHtml()
        finally:
            dialog.close()

    def test_other_pages_have_no_link(self, qapp) -> None:
        dialog = OnboardingDialog()
        try:
            dialog._show_page(0)
            assert '<a href="file:' not in dialog._body.toHtml()
        finally:
            dialog.close()

    def test_no_link_when_manual_missing(self, qapp, monkeypatch) -> None:
        """A doc that is simply not bundled is not a failure: no link, no error."""
        from kokertechdfs.ui import onboarding as onb_mod

        monkeypatch.setattr(onb_mod, "_user_manual_path", lambda: None)
        dialog = OnboardingDialog()
        try:
            dialog._show_page(self._QUICKSTART)
            assert '<a href="file:' not in dialog._body.toHtml()
            assert "10 Minutes" in dialog._title.text()
            assert dialog._status.isHidden()
        finally:
            dialog.close()

    def test_clicking_link_opens_manual_in_browser(self, qapp, tmp_path, monkeypatch) -> None:
        from PySide6.QtCore import QUrl

        opened: list[str] = []
        import kokertechdfs.exports as exports_mod

        monkeypatch.setattr(
            exports_mod, "open_exported_file", lambda path: opened.append(str(path)) or True
        )
        manual = tmp_path / "USER_MANUAL.md"
        manual.write_text("# manual", encoding="utf-8")

        dialog = OnboardingDialog()
        try:
            dialog._open_manual_link(QUrl.fromLocalFile(str(manual)))
            # QUrl normalizes separators, so compare resolved paths.
            assert [Path(p) for p in opened] == [manual.resolve()]
            # Body text is left intact on success.
            assert "10 Minutes" not in dialog._title.text()
        finally:
            dialog.close()

    def test_failed_open_reports_error_and_keeps_link(self, qapp, tmp_path, monkeypatch) -> None:
        """A failed open must report why AND leave the link available to retry."""
        from PySide6.QtCore import QUrl

        import kokertechdfs.exports as exports_mod

        monkeypatch.setattr(exports_mod, "open_exported_file", lambda path: False)

        dialog = OnboardingDialog()
        try:
            dialog._show_page(self._QUICKSTART)
            assert '<a href="file:' in dialog._body.toHtml()

            dialog._open_manual_link(QUrl.fromLocalFile(str(tmp_path / "gone.md")))

            # The affordance survives the failure it caused.
            assert '<a href="file:' in dialog._body.toHtml()
            assert "Open the complete user manual" in dialog._body.toPlainText()
            # And the operator is told what went wrong.
            assert not dialog._status.isHidden()
            assert "could not open" in dialog._status.text().lower()
            assert dialog._status.accessibleName() == "Manual link status"
        finally:
            dialog.close()

    def test_failed_open_without_a_path_still_reports(self, qapp, monkeypatch) -> None:
        """A link with no local file is a failure that must also be reported."""
        from PySide6.QtCore import QUrl

        dialog = OnboardingDialog()
        try:
            dialog._show_page(self._QUICKSTART)
            dialog._open_manual_link(QUrl("https://example.invalid/manual"))
            assert not dialog._status.isHidden()
            assert "could not open" in dialog._status.text().lower()
            assert '<a href="file:' in dialog._body.toHtml()
        finally:
            dialog.close()

    def test_successful_open_clears_any_error(self, qapp, tmp_path, monkeypatch) -> None:
        """A later success must not leave a stale error on screen."""
        from PySide6.QtCore import QUrl

        import kokertechdfs.exports as exports_mod

        monkeypatch.setattr(exports_mod, "open_exported_file", lambda path: False)
        dialog = OnboardingDialog()
        try:
            dialog._show_page(self._QUICKSTART)
            manual = tmp_path / "USER_MANUAL.md"
            manual.write_text("# manual", encoding="utf-8")
            dialog._open_manual_link(QUrl.fromLocalFile(str(tmp_path / "gone.md")))
            assert not dialog._status.isHidden()

            monkeypatch.setattr(exports_mod, "open_exported_file", lambda path: True)
            dialog._open_manual_link(QUrl.fromLocalFile(str(manual)))
            assert dialog._status.isHidden()
        finally:
            dialog.close()


class TestSplashAccessibility:
    """Splash labels have accessible names."""

    def test_accessible_names_present(self, qapp) -> None:
        from kokertechdfs.ui.splash import BootSplash

        splash = BootSplash(duration_ms=0)
        try:
            assert splash._brand.accessibleName() == "Application name"
            assert splash._subtitle.accessibleName() == "Application tagline"
            assert splash._progress.accessibleName() == "Startup progress"
        finally:
            splash.close()
