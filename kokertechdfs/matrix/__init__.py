"""Restrained matrix visual effects used by the GUI splash and header.

This package provides the :class:`~kokertechdfs.matrix.rain.MatrixRainWidget`
— a QPainter-based falling-glyph animation that backs the boot splash
and header accent band.  The animation is lightweight (timer-driven,
~30 fps) and self-stops when hidden.
"""

from kokertechdfs.matrix.rain import MatrixRainWidget

__all__ = ["MatrixRainWidget"]
