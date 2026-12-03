# Author: Eduardo Mucelli Rezende Oliveira
# E-mail: edumucelli@gmail.com
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.

"""Shared Cairo drawing helpers for applet renderers."""

from __future__ import annotations

import math

import cairo

from docking.core.math import clamp

ROUNDED_TILE_RADIUS_RATIO = 0.14


def rounded_rect(
    *,
    cr: cairo.Context,
    x: float,
    y: float,
    width: float,
    height: float,
    radius: float,
) -> None:
    """Add a closed rounded-rectangle sub-path to *cr*."""
    radius = clamp(radius, 0.0, min(width, height) / 2)
    cr.new_sub_path()
    cr.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
    cr.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
    cr.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
    cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
    cr.close_path()


def draw_centered_label(
    *,
    cr: cairo.Context,
    text: str,
    cx: float,
    cy: float,
    font_size: float,
) -> None:
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(font_size)
    xb, _yb, width, _height, _xa, _ya = cr.text_extents(text)
    ascent, descent, _height, _max_x_advance, _max_y_advance = cr.font_extents()
    cr.set_source_rgb(1.0, 1.0, 1.0)
    cr.move_to(cx - width / 2 - xb, cy + (ascent - descent) / 2)
    cr.show_text(text)
