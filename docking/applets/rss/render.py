"""Cairo rendering for the RSS dock and catalog icon."""

import math

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf

from docking.applets.draw import rounded_rect


def render_icon(*, size: int) -> GdkPixbuf.Pixbuf | None:
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surface)
    cr.scale(size, size)
    rounded_rect(cr=cr, x=0.07, y=0.07, width=0.86, height=0.86, radius=0.18)
    cr.set_source_rgb(0.82, 0.30, 0.08)
    cr.fill()
    cr.set_source_rgb(1.0, 0.97, 0.91)
    cr.arc(0.29, 0.71, 0.062, 0, math.tau)
    cr.fill()
    cr.set_line_width(0.085)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for radius in (0.23, 0.43):
        cr.arc(0.29, 0.71, radius, -math.pi / 2, 0)
        cr.stroke()
    return Gdk.pixbuf_get_from_surface(surface, 0, 0, size, size)
