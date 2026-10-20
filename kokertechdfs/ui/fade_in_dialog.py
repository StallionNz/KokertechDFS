"""Mixin that guarantees dialog visibility on show.

Use as a base class alongside QDialog::

    class MyDialog(FadeInDialogMixin, QDialog):
        ...

The mixin ensures ``windowOpacity`` is set to 1.0 in
:meth:`showEvent` so the dialog is always visible regardless of
platform opacity support.
"""

from __future__ import annotations

from typing import Any, cast

from PySide6.QtWidgets import QDialog


class FadeInDialogMixin:
    """Mixin that guarantees a dialog is visible on first show.

    Must be combined with a QDialog subclass.  The MRO should place this
    mixin **before** QDialog so its ``showEvent`` runs first::

        class MyDialog(FadeInDialogMixin, QDialog):
            ...
    """

    def showEvent(self, event: Any) -> None:  # noqa: N802 — Qt naming
        # The mixin has no QDialog base of its own, so the inherited handler is
        # resolved through the MRO rather than called directly: another mixin
        # placed before QDialog still gets its chance to run.
        parent_show = getattr(super(), "showEvent", None)
        if callable(parent_show):
            parent_show(event)
        # The documented contract is that this mixin is combined with QDialog.
        cast(QDialog, self).setWindowOpacity(1.0)
