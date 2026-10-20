"""Mixin that guarantees dialog visibility on show.

Use as a base class alongside QDialog::

    class MyDialog(FadeInDialogMixin, QDialog):
        ...

The mixin ensures ``windowOpacity`` is set to 1.0 in
:meth:`showEvent` so the dialog is always visible regardless of
platform opacity support.
"""

from __future__ import annotations

from typing import Any


class FadeInDialogMixin:
    """Mixin that guarantees a dialog is visible on first show.

    Must be combined with a QDialog subclass.  The MRO should place this
    mixin **before** QDialog so its ``showEvent`` runs first::

        class MyDialog(FadeInDialogMixin, QDialog):
            ...
    """

    def showEvent(self, event: Any) -> None:  # noqa: N802 — Qt naming
        super().showEvent(event)
        self.setWindowOpacity(1.0)
