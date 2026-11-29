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

"""Cairo renderer for the dock's visible output and micro-animations.

What this renderer is responsible for

This module answers one question:

    "Given the current dock frame and visual state, what pixels should be drawn?"

It is intentionally view-only. It should not:

- decide hover policy,
- decide autohide policy,
- mutate the model,
- launch applications,
- resolve item targeting.

Those decisions happen elsewhere. The renderer consumes their results.

Why renderer and geometry are separate

The renderer used to be a tempting place to re-derive visual bounds and item
positions. That leads to drift:

- renderer says icon is here,
- hover says icon is slightly elsewhere,
- menus use another targeting model,
- tooltips anchor from yet another guess.

The current model is:

    DockGeometryFrame
      |
      +--> renderer draws from it
      +--> hover/mouse/menu/dnd also consume it

That means the renderer is no longer the owner of item placement. It is the
consumer of an authoritative frame.

Rendering layers

The dock is painted in a specific order because layers overlap semantically:

1. shelf background
2. shelf active-item glow
3. icons / applets / separators
4. running indicators
5. urgent edge glow when hidden

ASCII view:

    +----------------------------------------------+
    | urgent edge glow (only when hidden)          |
    |----------------------------------------------|
    | running indicators                           |
    | icons / applets / separators                 |
    | shelf glow                                   |
    | shelf background                             |
    +----------------------------------------------+

Changing that order changes behavior, not just aesthetics.

One-dimensional layout, two-dimensional drawing

The dock layout is fundamentally one-dimensional:

- bottom/top dock -> items arranged along X
- left/right dock -> items arranged along Y

The geometry/layout system computes positions in that 1D main-axis space.
The renderer then maps those results into actual 2D draw positions.

That design matters because it keeps all of these aligned:

- zoom math,
- hit testing,
- insertion logic,
- icon positions,
- popup anchors.

If the renderer had its own separate 2D placement logic, the dock would drift
again.

Autohide and rendering

Autohide contributes two visual parameters:

- hide_offset
  how far the dock has moved toward the edge

- zoom_progress (consumed by geometry layer, not the renderer)

Visually:

    fully visible
    [ icons centered on shelf ]

    hiding
    [ icons slide toward edge ] + [ zoom influence decays ]

    hidden
    [ dock mostly gone ] + [ optional urgent edge signal ]

The renderer does not decide those values; it simply makes them visible.

Why offscreen composition is required

The dock window is transparent and compositor-managed. Painting directly to the
target surface in several incremental steps can produce transient clear/repaint
artifacts that the compositor catches as flicker.

So the renderer uses this pattern:

    draw entire frame offscreen
       |
       +--> single blit to visible surface

That makes the result appear atomically instead of revealing intermediate
painting stages.

Shelf transform model

Shelf primitives are conceptually authored in one orientation and then
transformed for the others. That avoids maintaining four almost-identical
variants of corner, gradient, and body math.

In other words:

    one shelf language
      +
    position-dependent transform
      =
    all dock edges

Renderer-local animation state

Not all visual state belongs in the model. Some values are purely presentational
and exist only to make transitions look continuous:

- slide offsets during reorder
- smoothed shelf width
- hover lighten fade values
- average icon-color cache for glows

These caches belong here because they are:

- derived from current UI inputs,
- short-lived,
- irrelevant to application/domain state,
- purely about how the dock looks while changing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from docking.applets.separator.state import STYLE_LINE
from docking.core.config import DockItemClickEffect
from docking.core.position import Position, is_horizontal
from docking.core.theme import (
    RGB,
    RGBA,
    ActiveShape,
    ActiveTint,
    IndicatorFill,
    IndicatorStyle,
)
from docking.log import get_logger
from docking.ui.autohide import HideState
from docking.ui.effects import (
    average_icon_color,
    click_effect_angle,
    click_effect_scale,
    ease_out_cubic,
    easing_bounce,
)
from docking.ui.geometry import DockGeometryFrame, dock_edge_padding, map_icon_position
from docking.ui.overlays import draw_count_badge, draw_progress_bar
from docking.ui.shelf import clip_shelf_background, draw_shelf_background, rounded_rect

if TYPE_CHECKING:
    from docking.core.config import Config
    from docking.core.items import DockItem, IconPixmapLike
    from docking.core.layout import LayoutItem
    from docking.core.theme import Theme
    from docking.platform.model import DockModel


SHELF_SMOOTH_FACTOR = 0.3
SLIDE_MOVE_THRESHOLD = 2.0
SLIDE_DURATION_US = 140_000
SLIDE_CLEAR_THRESHOLD = 0.5
INDICATOR_SPACING_MULT = 3
INDICATOR_GLOW_RADIUS_MULT = 4.0  # glow extends N x the solid-dot radius

HOVER_LIGHTEN_FRAME_MS = 16

log = get_logger("renderer")
SEPARATOR_LINE_WIDTH_PX = 2.0
SEPARATOR_LINE_START_RATIO = 0.1
SEPARATOR_LINE_END_RATIO = 0.9
ACTIVE_GLOW_PADDING_RATIO = 0.15
URGENT_GLOW_INNER_STOP = 0.33
URGENT_GLOW_INNER_ALPHA = 0.66
URGENT_GLOW_OUTER_STOP = 0.66
URGENT_GLOW_OUTER_ALPHA = 0.33
RECENT_APPS_ICON_OPACITY = 0.85


@dataclass(frozen=True)
class RenderState:
    """Transient per-frame view state consumed by :meth:`DockRenderer.draw`.

    Frozen so the renderer (and any future caller wanting "did anything
    change?") can rely on value equality.
    """

    hide_offset: float = 0.0
    drag_index: int = -1
    drop_insert_index: int = -1
    hovered_id: str = ""
    drop_target_id: str = ""
    cursor_main: float = -1.0
    input_region_alpha: float = 0.0


@dataclass
class _IconSurfaceCacheEntry:
    """Cached Cairo surface produced from an item's pixbuf-like icon."""

    icon: IconPixmapLike
    size: tuple[int, int]
    surface: cairo.ImageSurface

    def matches(self, *, item: DockItem) -> bool:
        # GdkPixbuf dimensions stay constant for the lifetime of the object.
        return self.icon is item.icon and (
            isinstance(self.icon, GdkPixbuf.Pixbuf)
            or self.size == (self.icon.get_width(), self.icon.get_height())
        )


@dataclass
class _OffscreenSurfaceCache:
    """Reusable full-frame backing surface for atomic window blits."""

    width: int
    height: int
    surface: cairo.Surface

    def matches(self, *, width: int, height: int) -> bool:
        return self.width == width and self.height == height


@dataclass
class _RendererCache:
    """Renderer-owned reusable artifacts and their lookup metrics.

    This object is the cache boundary for resources derived from render inputs
    and reused across frames: per-item icon surfaces, per-item average icon
    colors, and the size-matched offscreen frame surface.
    """

    icon_surfaces: dict[str, _IconSurfaceCacheEntry]
    icon_colors: dict[str, RGB]
    offscreen_surface: _OffscreenSurfaceCache | None = None

    def cached_icon_surface_for(self, *, item: DockItem) -> cairo.ImageSurface | None:
        """Return a reusable icon surface when the item's cache key still matches."""
        if item.icon is None:
            self.icon_surfaces.pop(item.desktop_id, None)
            return None
        cached = self.icon_surfaces.get(item.desktop_id)
        if cached is not None and cached.matches(item=item):
            return cached.surface
        return None

    def store_icon_surface(
        self,
        *,
        item: DockItem,
        surface: cairo.ImageSurface,
    ) -> cairo.ImageSurface | None:
        """Store a newly built icon surface under the item's current key."""
        icon = item.icon
        if icon is None:
            self.icon_surfaces.pop(item.desktop_id, None)
            return None
        self.icon_surfaces[item.desktop_id] = _IconSurfaceCacheEntry(
            icon=icon,
            size=(icon.get_width(), icon.get_height()),
            surface=surface,
        )
        return surface

    def prune_icon_surfaces(self, *, items: list[DockItem]) -> None:
        """Drop cached per-item artifacts for items no longer in the frame."""
        active_ids = {item.desktop_id for item in items if item.icon is not None}
        for desktop_id in list(self.icon_surfaces):
            if desktop_id not in active_ids:
                self.icon_surfaces.pop(desktop_id, None)
        for desktop_id in list(self.icon_colors):
            if desktop_id not in active_ids:
                self.icon_colors.pop(desktop_id, None)

    def icon_color_for(self, *, item: DockItem) -> RGB:
        """Compute average icon color once and reuse it for glow rendering."""
        color = self.icon_colors.get(item.desktop_id)
        if color is None:
            color = average_icon_color(pixbuf=item.icon)
            self.icon_colors[item.desktop_id] = color
        return color

    def offscreen_surface_for(
        self,
        *,
        cr: cairo.Context,
        width: int,
        height: int,
    ) -> cairo.Surface:
        """Return a size-matched offscreen surface, reusing it across draws."""
        cached = self.offscreen_surface
        if cached is not None and cached.matches(width=width, height=height):
            return cached.surface
        surface = cr.get_target().create_similar(
            cairo.Content.COLOR_ALPHA,
            width,
            height,
        )
        self.offscreen_surface = _OffscreenSurfaceCache(
            width=width,
            height=height,
            surface=surface,
        )
        return surface


def _apply_indicator_glow_brush(
    cr: cairo.Context,
    *,
    center_x: float,
    center_y: float,
    radius: float,
    color: RGBA,
) -> None:
    """Set the current Cairo source to Plank's radial-halo gradient.

    Hot white core blends through the indicator color to a transparent
    outer edge. Stops match Plank's DockTheme indicator gradient. The
    color's alpha multiplies every stop so themes that dial back the
    indicator color get a subtler glow.
    """
    r, g, b, a = color
    grad = cairo.RadialGradient(center_x, center_y, 0, center_x, center_y, radius)
    grad.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 1.0 * a)
    grad.add_color_stop_rgba(0.1, r, g, b, 1.0 * a)
    grad.add_color_stop_rgba(0.2, r, g, b, 0.6 * a)
    grad.add_color_stop_rgba(0.25, r, g, b, 0.25 * a)
    grad.add_color_stop_rgba(0.5, r, g, b, 0.15 * a)
    grad.add_color_stop_rgba(1.0, r, g, b, 0.0)
    cr.set_source(grad)


def _draw_indicator_dashes(
    cr: cairo.Context,
    cx: float,
    cy: float,
    radius: float,
    spacing: float,
    count: int,
    horizontal: bool,
    color: RGBA,
    fill: IndicatorFill,
) -> None:
    """Draw rounded pill-shaped dashes as running indicators.

    With ``fill=GLOW`` the dash footprint stays the same but the brush
    becomes a radial halo centered on the dash midpoint, giving the dash
    a soft, glowing edge instead of a hard fill.
    """
    w = radius * 3  # dash length along main axis
    h = radius  # dash thickness
    corner = h / 2
    glow_radius = radius * INDICATOR_GLOW_RADIUS_MULT
    for j in range(count):
        offset = (j - (count - 1) / 2) * spacing
        if horizontal:
            x, y, rect_w, rect_h = cx + offset - w / 2, cy - h / 2, w, h
            mid_x, mid_y = cx + offset, cy
        else:
            x, y, rect_w, rect_h = cx - h / 2, cy + offset - w / 2, h, w
            mid_x, mid_y = cx, cy + offset
        rounded_rect(cr, x, y, rect_w, rect_h, corner)
        if fill is IndicatorFill.GLOW:
            _apply_indicator_glow_brush(
                cr, center_x=mid_x, center_y=mid_y, radius=glow_radius, color=color
            )
        else:
            cr.set_source_rgba(*color)
        cr.fill()


def _draw_indicator_dots(
    cr: cairo.Context,
    cx: float,
    cy: float,
    radius: float,
    spacing: float,
    count: int,
    horizontal: bool,
    color: RGBA,
    fill: IndicatorFill,
) -> None:
    """Draw circular dots as running indicators.

    With ``fill=GLOW`` each dot expands to a soft radial halo (Plank's
    LEGACY/GLOW look) instead of the flat disc.
    """
    glow_radius = radius * INDICATOR_GLOW_RADIUS_MULT
    paint_radius = glow_radius if fill is IndicatorFill.GLOW else radius
    for j in range(count):
        offset = (j - (count - 1) / 2) * spacing
        if horizontal:
            x, y = cx + offset, cy
        else:
            x, y = cx, cy + offset
        cr.arc(x, y, paint_radius, 0, 2 * math.pi)
        if fill is IndicatorFill.GLOW:
            _apply_indicator_glow_brush(
                cr, center_x=x, center_y=y, radius=glow_radius, color=color
            )
        else:
            cr.set_source_rgba(*color)
        cr.fill()


_INDICATOR_DRAWERS = {
    IndicatorStyle.DASHES: _draw_indicator_dashes,
    IndicatorStyle.DOTS: _draw_indicator_dots,
}


def _window_count_label(count: int) -> str:
    return "99+" if count > 99 else str(max(1, count))


def _window_count_bar_height(*, base_size: int, radius: float) -> float:
    return max(radius * 3.0, base_size * 0.18)


def _window_count_dot_height(*, count: int, base_size: int, radius: float) -> float:
    if count <= 1:
        return radius * 2.0
    return float(round(max(radius * 4.2, base_size * 0.22)))


def _snap_count_indicator_rect(
    *,
    cx: float,
    cy: float,
    width: float,
    height: float,
) -> tuple[float, float, float, float]:
    width = float(max(1, round(width)))
    height = float(max(1, round(height)))
    return (
        float(round(cx - width / 2.0)),
        float(round(cy - height / 2.0)),
        width,
        height,
    )


def _inset_count_indicator_anchor(
    *,
    cx: float,
    cy: float,
    cross_extent: float,
    radius: float,
    pos: Position,
) -> tuple[float, float]:
    extra_inset = max(0.0, cross_extent / 2.0 - radius)
    if pos == Position.BOTTOM:
        cy -= extra_inset
    elif pos == Position.TOP:
        cy += extra_inset
    elif pos == Position.LEFT:
        cx += extra_inset
    else:  # RIGHT
        cx -= extra_inset
    return cx, cy


def _draw_indicator_count_bar(
    *,
    cr: cairo.Context,
    cx: float,
    cy: float,
    count: int,
    base_size: int,
    radius: float,
) -> None:
    """Draw one running indicator bar, adding a count when there are many windows."""
    label = _window_count_label(count)
    show_label = count > 1
    height = _window_count_bar_height(base_size=base_size, radius=radius)
    min_width = max(radius * 8.0, base_size * 0.38)

    cr.save()
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(max(8.0, base_size * 0.16))
    ext = cr.text_extents(label)
    padding_x = height * 0.45
    width = max(min_width, ext.width + 2.0 * padding_x) if show_label else min_width
    x, y, width, height = _snap_count_indicator_rect(
        cx=cx,
        cy=cy,
        width=width,
        height=height,
    )

    rounded_rect(cr, x, y, width, height, height / 2.0)
    cr.fill()

    if show_label:
        ascent, descent, *_ = cr.font_extents()
        center_x = x + width / 2.0
        center_y = y + height / 2.0
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.92)
        text_x = center_x - (ext.width / 2.0 + ext.x_bearing)
        text_y = center_y + (ascent - descent) / 2.0
        cr.move_to(text_x, text_y)
        cr.show_text(label)

    cr.restore()


def _draw_indicator_count_dots(
    *,
    cr: cairo.Context,
    cx: float,
    cy: float,
    count: int,
    base_size: int,
    radius: float,
) -> None:
    """Draw a compact numeric dot in the running-indicator position."""
    if count <= 1:
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.fill()
        return

    label = _window_count_label(count)
    cr.save()
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(max(8.0, base_size * 0.15))
    ext = cr.text_extents(label)
    height = _window_count_dot_height(count=count, base_size=base_size, radius=radius)
    width = height if count < 10 else max(height, ext.width + height * 0.55)
    x, y, width, height = _snap_count_indicator_rect(
        cx=cx,
        cy=cy,
        width=width,
        height=height,
    )

    rounded_rect(cr, x, y, width, height, height / 2.0)
    cr.fill()

    ascent, descent, *_ = cr.font_extents()
    center_x = x + width / 2.0
    center_y = y + height / 2.0
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.92)
    cr.move_to(
        center_x - (ext.width / 2.0 + ext.x_bearing),
        center_y + (ascent - descent) / 2.0,
    )
    cr.show_text(label)
    cr.restore()


# Opacity a glow holds at when its pulse period is unusable: the value the sine
# wave starts from, so a steady glow matches the first animation frame.
_STEADY_GLOW_OPACITY = 0.2 + 0.75 * (math.sin(0.0) + 1) / 2


def compute_urgent_glow_opacity(
    elapsed_us: int, glow_time_ms: int, pulse_ms: int
) -> float:
    """Pulsing opacity for urgent glow (pure function, testable).

    Returns 0.0 after glow_time expires. Otherwise oscillates between
    ~0.2 and ~0.95 via sine wave with period = pulse_ms.
    """
    glow_time_us = glow_time_ms * 1000
    if elapsed_us >= glow_time_us or elapsed_us < 0:
        return 0.0
    if pulse_ms <= 0:
        # A theme file can set `urgent_pulse_ms` to 0, which would divide by
        # zero on every frame and abort the whole draw handler.
        return _STEADY_GLOW_OPACITY
    pulse_us = pulse_ms * 1000
    phase = elapsed_us / pulse_us * 2 * math.pi
    return 0.2 + 0.75 * (math.sin(phase) + 1) / 2


def has_active_urgent_glow(
    *,
    model: DockModel,
    theme: Theme,
    autohide_state: HideState | None,
    now_us: int,
) -> bool:
    """Return True when any urgent item should still be pulsing at the edge."""
    if autohide_state != HideState.HIDDEN:
        return False
    glow_time_us = theme.urgent_glow_time_ms * 1000
    for item in model.visible_items():
        if item.last_urgent > 0 and (now_us - item.last_urgent) < glow_time_us:
            return True
    return False


def _is_separator_item(item: DockItem) -> bool:
    return item.desktop_id.startswith("applet://separator")


def _separator_prefs(item: DockItem, config: Config) -> tuple[str, bool]:
    key = item.desktop_id.removeprefix("applet://")
    prefs = config.applet_prefs.get(key, {})
    style = prefs.get("style", "space")
    invert = bool(prefs.get("invert_color", False))
    return str(style), invert


def _brightness(rgba: tuple[float, float, float, float]) -> float:
    return 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]


class DockRenderer:
    """Stateful Cairo renderer for dock visuals and micro-animations.

    The class keeps small presentation caches between frames (slide offsets,
    hover fade values, shelf smoothing, icon color cache) so transitions look
    continuous even though each frame is recomputed from current state.
    """

    def __init__(self) -> None:
        self.slide_offsets: dict[str, float] = {}
        self._slide_starts: dict[str, tuple[int, float]] = {}
        self.prev_positions: dict[str, float] = {}
        self.prev_widths: dict[str, int] = {}
        self._slide_layout_context: tuple[object, ...] | None = None
        self.smooth_shelf_w: float = 0.0
        self._hover_lighten: dict[str, float] = {}
        self._cache = _RendererCache(icon_surfaces={}, icon_colors={})

    @staticmethod
    def has_active_urgent_glow(
        *,
        model: DockModel,
        theme: Theme,
        autohide_state: HideState | None,
        now_us: int,
    ) -> bool:
        """Delegate urgent-edge redraw eligibility to the pure helper."""
        return has_active_urgent_glow(
            model=model,
            theme=theme,
            autohide_state=autohide_state,
            now_us=now_us,
        )

    @staticmethod
    def compute_dock_size(
        model: DockModel,
        config: Config,
        theme: Theme,
    ) -> tuple[int, int]:
        """Compute base dock dimensions (no zoom)."""
        items = model.visible_items()
        num_items = len(items)
        icon_size = config.icon_size
        total_main = sum(item.main_size or icon_size for item in items)
        width = int(
            theme.horizontal_padding * 2
            + total_main
            + max(0, num_items - 1) * theme.item_padding
        )
        height = int(icon_size + theme.top_padding + theme.bottom_padding)
        return max(width, 1), max(height, 1)

    def draw(
        self,
        cr: cairo.Context,
        widget: Gtk.DrawingArea,
        frame: DockGeometryFrame,
        config: Config,
        theme: Theme,
        state: RenderState,
    ) -> None:
        """Main draw entry point -- called on every 'draw' signal.

        The current `DockGeometryFrame` is built by the window/event layer and
        reused here so rendering does not rebuild a conflicting geometry
        snapshot.
        """
        alloc = widget.get_allocation()
        width, height = alloc.width, alloc.height

        # Render to offscreen surface, then blit atomically with SOURCE.
        # With set_double_buffered(False), we draw directly to the X11
        # backing surface. CLEAR+draw leaves a transparent gap between
        # frames that the compositor can catch. Offscreen avoids this:
        # the window surface is only touched once (the SOURCE blit).
        offscreen = self._cache.offscreen_surface_for(
            cr=cr,
            width=width,
            height=height,
        )
        ocr = cairo.Context(offscreen)
        ocr.save()
        ocr.set_operator(cairo.OPERATOR_CLEAR)
        ocr.paint()
        ocr.restore()
        self._draw_content(
            cr=ocr,
            frame=frame,
            config=config,
            theme=theme,
            state=state,
        )
        if state.input_region_alpha > 0:
            # Win32 tests the alpha of a layered window to decide whether a
            # pointer event passes through. Put the alpha floor behind the
            # dock pixels so transparent corners can still take dock input.
            #
            #   alpha in a transparent pixel   outside cursor_rect  0
            #                                   inside cursor_rect  1 / 255
            #
            #   CLEAR offscreen -> paint dock -> DEST_OVER the input floor
            #                                        |
            #                                        v
            #                         SOURCE the full frame to the window
            #
            # DEST_OVER keeps existing icon and shelf colors in front.
            # SOURCE replaces the old frame so a displaced input region
            # cannot leave event-catching pixels behind.
            rect = frame.cursor_rect
            ocr.save()
            ocr.set_operator(cairo.OPERATOR_DEST_OVER)
            ocr.set_source_rgba(0, 0, 0, state.input_region_alpha)
            ocr.rectangle(rect.x, rect.y, rect.w, rect.h)
            ocr.fill()
            ocr.restore()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(offscreen, 0, 0)
        cr.paint()

    def _draw_content(
        self,
        cr: cairo.Context,
        frame: DockGeometryFrame,
        config: Config,
        theme: Theme,
        state: RenderState,
    ) -> None:
        """Render all dock content to a Cairo context."""
        # Unpack once so the rest of this method (and helpers) reads naturally.
        hide_offset = state.hide_offset
        drag_index = state.drag_index
        drop_insert_index = state.drop_insert_index
        hovered_id = state.hovered_id
        drop_target_id = state.drop_target_id
        cursor_main = state.cursor_main

        pos = config.pos
        width = frame.window_rect.w
        height = frame.window_rect.h
        items = [item_geometry.item for item_geometry in frame.item_geometries]
        if not items:
            self.slide_offsets.clear()
            self._slide_starts.clear()
            self.prev_positions.clear()
            self.prev_widths.clear()
            return
        self._cache.prune_icon_surfaces(items=items)

        icon_size = config.icon_size
        has_custom_alignment = getattr(config, "dock_alignment", 0.5) != 0.5
        layout = [item_geometry.layout_item for item_geometry in frame.item_geometries]
        cross_size = frame.cross_size
        content_cross_origin = frame.content_cross_origin
        icon_hide = hide_offset

        # Include the drop gap so shelf expands to cover displaced items
        drop_gap = icon_size + theme.item_padding if drop_insert_index >= 0 else 0
        icon_offset = frame.zoomed_main_offset
        previous_ids = set(self.prev_positions)
        current_ids = {item.desktop_id for item in items}
        membership_changed = bool(previous_ids) and previous_ids != current_ids
        current_widths = {
            item.desktop_id: layout_item.width
            for item, layout_item in zip(items, layout, strict=True)
        }
        layout_widths_changed = (
            bool(self.prev_widths)
            and set(self.prev_widths) == current_ids
            and self.prev_widths != current_widths
        )

        # Shelf coordinates from pre-computed geometry frame (no recomputation)
        target_shelf_w = frame.shelf_main_extent
        if (
            self.smooth_shelf_w == 0.0
            or drop_gap > 0
            or hide_offset > 0
            or membership_changed
            or layout_widths_changed
            or has_custom_alignment
        ):
            if membership_changed:
                log.debug(
                    "snap shelf width on membership change: old=%s new=%s width=%.2f",
                    sorted(previous_ids),
                    sorted(current_ids),
                    target_shelf_w,
                )
            self.smooth_shelf_w = target_shelf_w
        else:
            self.smooth_shelf_w += (
                target_shelf_w - self.smooth_shelf_w
            ) * SHELF_SMOOTH_FACTOR
        shelf_main_extent = self.smooth_shelf_w
        shelf_main_pos = frame.shelf_main_pos
        bg_height = frame.shelf_cross_extent
        as_bottom_bg_y = frame.shelf_as_bottom_y

        # Two nested Cairo states keep the shelf clip away from icons, which
        # are free to zoom and bounce beyond the rounded background.
        #
        #   window coordinates
        #     + save and transform to shelf coordinates
        #     |   paint shelf fill and strokes
        #     |   + save and clip to the shelf path
        #     |   | paint active and drop-target glows
        #     |   + restore the previous clip
        #     + restore the window transform
        #   paint icons and indicators in window coordinates
        #
        # Apply the same transform to the clip and shelf path so their
        # corners match on every edge.
        cr.save()
        self._apply_shelf_transform(
            cr=cr,
            pos=pos,
            width=width,
            height=height,
        )
        draw_shelf_background(
            cr=cr,
            x=shelf_main_pos,
            y=as_bottom_bg_y,
            w=shelf_main_extent,
            h=bg_height,
            theme=theme,
        )

        cr.save()
        if clip_shelf_background(
            cr=cr,
            x=shelf_main_pos,
            y=as_bottom_bg_y,
            w=shelf_main_extent,
            h=bg_height,
            theme=theme,
        ):
            # Active glow (drawn in shelf transform space)
            uses_icon_color = theme.active_tint is ActiveTint.ICON
            for item, li in zip(items, layout, strict=True):
                if item.is_active:
                    if uses_icon_color:
                        r, g, b = self._cache.icon_color_for(item=item)
                        active_color: RGBA = (r, g, b, 1.0)
                    else:
                        active_color = theme.active_color
                    self._draw_active_glow(
                        cr=cr,
                        li=li,
                        icon_size=icon_size,
                        icon_offset=icon_offset,
                        bg_y=as_bottom_bg_y,
                        bg_height=bg_height,
                        shelf_x=shelf_main_pos,
                        shelf_w=shelf_main_extent,
                        color=active_color,
                        shape=theme.active_shape,
                        glow_opacity=theme.glow_opacity,
                    )

            # Drop-target glow: green highlight when dragging a file over a launcher.
            # Always rendered as a linear gradient so the affordance is recognisable
            # regardless of the theme's active_shape.
            if drop_target_id:
                for item, li in zip(items, layout, strict=True):
                    if item.desktop_id == drop_target_id:
                        self._draw_active_glow(
                            cr=cr,
                            li=li,
                            icon_size=icon_size,
                            icon_offset=icon_offset,
                            bg_y=as_bottom_bg_y,
                            bg_height=bg_height,
                            shelf_x=shelf_main_pos,
                            shelf_w=shelf_main_extent,
                            color=(0.2, 0.8, 0.3, 1.0),
                            shape=ActiveShape.LINEAR,
                            glow_opacity=theme.glow_opacity,
                        )
                        break
        cr.restore()
        cr.restore()

        # --- Draw icons ---
        main_extent = width if is_horizontal(pos=pos) else height
        layout_context: tuple[object, ...] = (pos, main_extent)
        if has_custom_alignment:
            # Geometry already animates zoom. Extra slides would move growing
            # corner icons outside their clamped shelf and current hit regions.
            layout_context += (
                getattr(config, "dock_alignment", 0.5),
                tuple(item.scale for item in layout),
            )
        self._update_slide_offsets(
            items=items,
            layout=layout,
            icon_offset=icon_offset,
            layout_context=layout_context,
            follows_cursor=(
                cursor_main >= 0
                and config.zoom_enabled
                and drag_index < 0
                and drop_insert_index < 0
                and not drop_target_id
                and hide_offset == 0
            ),
        )

        gap = icon_size + theme.item_padding if drop_insert_index >= 0 else 0
        self._update_hover_lighten(items=items, hovered_id=hovered_id, theme=theme)

        # Hide offset: distance to push content toward the screen edge
        hide_cross = icon_hide * cross_size
        click_effect = (
            getattr(config, "dock_item_click_effect", DockItemClickEffect.BOUNCE.value)
            if getattr(config, "dock_item_click_effects_enabled", True)
            else ""
        )
        play_launch_bounce = click_effect == DockItemClickEffect.BOUNCE.value

        now = GLib.get_monotonic_time()
        for i, (item, li) in enumerate(zip(items, layout, strict=True)):
            item_w = li.width
            if i == drag_index or item_w <= 0:
                continue
            slide = self.slide_offsets.get(item.desktop_id, 0.0)
            drop_shift = gap if drop_insert_index >= 0 and i >= drop_insert_index else 0
            lighten = self._hover_lighten.get(item.desktop_id, 0.0)

            darken = 0.0
            click_duration_us = theme.click_time_ms * 1000
            if item.last_clicked > 0:
                ct = now - item.last_clicked
                if ct < click_duration_us:
                    darken = math.sin(math.pi * ct / click_duration_us) * 0.5

            # Bounce away from screen edge
            bounce = 0.0
            launch_duration_us = theme.launch_bounce_time_ms * 1000
            if play_launch_bounce and item.last_launched > 0:
                lt = now - item.last_launched
                bounce += (
                    easing_bounce(t=lt, duration=launch_duration_us, n=2)
                    * icon_size
                    * theme.launch_bounce_height
                )
            urgent_duration_us = theme.urgent_bounce_time_ms * 1000
            if item.last_urgent > 0:
                ut = now - item.last_urgent
                bounce += (
                    easing_bounce(t=ut, duration=urgent_duration_us, n=1)
                    * icon_size
                    * theme.urgent_bounce_height
                )

            effect_scale = (
                click_effect_scale(
                    click_effect, now - item.last_launched, launch_duration_us
                )
                if item.last_launched > 0
                else 1.0
            )
            scaled_size = item_w * li.scale * effect_scale
            main_pos = li.x + icon_offset + slide + drop_shift
            if effect_scale != 1.0:
                main_pos += (item_w * li.scale - scaled_size) / 2
                main_extent = width if is_horizontal(pos) else height
                main_pos = max(0.0, min(main_pos, main_extent - scaled_size))
            if _is_separator_item(item):
                self._draw_separator(
                    cr=cr,
                    item=item,
                    config=config,
                    theme=theme,
                    pos=pos,
                    main_pos=main_pos,
                    cross_size=cross_size,
                    main_size=scaled_size,
                    hide_cross=hide_cross,
                    bounce=bounce,
                    edge_origin=content_cross_origin,
                )
                continue
            ix, iy = map_icon_position(
                pos=pos,
                main_pos=main_pos,
                cross_size=cross_size,
                edge_padding=dock_edge_padding(theme=theme),
                scaled_size=scaled_size,
                hide_cross=hide_cross,
                bounce=bounce,
                edge_origin=content_cross_origin,
            )
            expected = frame.item_geometries[i].draw_rect
            render_x = math.floor(ix)
            render_y = math.floor(iy)
            if (
                abs(slide) > SLIDE_CLEAR_THRESHOLD
                or drop_shift != 0
                or bounce != 0.0
                or render_x != expected.x
                or render_y != expected.y
            ):
                log.debug(
                    (
                        "render item: id=%s frame=(%d,%d %dx%d) "
                        "rendered=(%d,%d %.1fx%.1f) "
                        "slide=%.2f drop_shift=%.2f bounce=%.2f layout_x=%.2f"
                    ),
                    item.desktop_id,
                    expected.x,
                    expected.y,
                    expected.w,
                    expected.h,
                    render_x,
                    render_y,
                    scaled_size,
                    scaled_size,
                    slide,
                    drop_shift,
                    bounce,
                    li.x,
                )
            self._draw_icon(
                cr=cr,
                item=item,
                config=config,
                li=li,
                base_size=item_w,
                x=ix,
                y=iy,
                lighten=lighten,
                darken=darken,
                effect_scale=effect_scale,
                angle=(
                    click_effect_angle(
                        effect=click_effect,
                        t=now - item.last_launched,
                        duration=launch_duration_us,
                    )
                    if item.last_launched > 0
                    else 0.0
                ),
            )

        # --- Draw indicators ---
        # While dragging, the dragged item's icon is rendered by GTK as a drag
        # image that follows the cursor, while its layout slot keeps advancing
        # as the model reorders. Drawing the dot at the slot drifts visibly
        # ahead of the cursor until the next reorder snap. Pin the dragged
        # item's indicator to the cursor instead so it tracks the drag ghost.
        for i, (item, li) in enumerate(zip(items, layout, strict=True)):
            item_w = li.width
            if not item.is_running or item_w <= 0:
                continue
            slide = self.slide_offsets.get(item.desktop_id, 0.0)
            drop_shift = gap if drop_insert_index >= 0 and i >= drop_insert_index else 0
            if i == drag_index and cursor_main >= 0:
                # Center the indicator under the cursor by passing a main_pos
                # such that _draw_indicator's "li.x + main_pos + scaled/2"
                # resolves to cursor_main.
                scaled_size = item_w * li.scale
                main_pos_indicator = cursor_main - li.x - scaled_size / 2
            else:
                main_pos_indicator = icon_offset + slide + drop_shift
            self._draw_indicator(
                cr=cr,
                item=item,
                li=li,
                show_window_count_numbers=config.show_window_count_numbers,
                base_size=item_w,
                main_pos=main_pos_indicator,
                cross_size=cross_size,
                hide_cross=hide_cross,
                theme=theme,
                pos=pos,
                edge_origin=content_cross_origin,
            )

        # --- Draw per-item overlays ---
        for i, (item, li) in enumerate(zip(items, layout, strict=True)):
            item_w = li.width
            show_badge = (
                item.badge_visible
                and item.badge_count > 0
                and config.show_launcher_badges
            )
            show_progress = item.progress_visible and config.show_launcher_progress
            if item_w <= 0 or (not show_badge and not show_progress):
                continue
            slide = self.slide_offsets.get(item.desktop_id, 0.0)
            drop_shift = gap if drop_insert_index >= 0 and i >= drop_insert_index else 0

            bounce = 0.0
            launch_duration_us = theme.launch_bounce_time_ms * 1000
            if play_launch_bounce and item.last_launched > 0:
                lt = now - item.last_launched
                bounce += (
                    easing_bounce(t=lt, duration=launch_duration_us, n=2)
                    * icon_size
                    * theme.launch_bounce_height
                )
            urgent_duration_us = theme.urgent_bounce_time_ms * 1000
            if item.last_urgent > 0:
                ut = now - item.last_urgent
                bounce += (
                    easing_bounce(t=ut, duration=urgent_duration_us, n=1)
                    * icon_size
                    * theme.urgent_bounce_height
                )

            effect_scale = (
                click_effect_scale(
                    click_effect, now - item.last_launched, launch_duration_us
                )
                if item.last_launched > 0
                else 1.0
            )
            scaled_size = item_w * li.scale * effect_scale
            main_pos = li.x + icon_offset + slide + drop_shift
            if effect_scale != 1.0:
                main_pos += (item_w * li.scale - scaled_size) / 2
                main_extent = width if is_horizontal(pos) else height
                main_pos = max(0.0, min(main_pos, main_extent - scaled_size))
            ix, iy = map_icon_position(
                pos=pos,
                main_pos=main_pos,
                cross_size=cross_size,
                edge_padding=dock_edge_padding(theme=theme),
                scaled_size=scaled_size,
                hide_cross=hide_cross,
                bounce=bounce,
                edge_origin=content_cross_origin,
            )

            if show_badge:
                self._draw_badge(
                    cr=cr,
                    x=ix,
                    y=iy,
                    size=scaled_size,
                    badge_count=item.badge_count,
                )
            if show_progress:
                self._draw_progress(
                    cr=cr,
                    x=ix,
                    y=iy,
                    size=scaled_size,
                    progress=item.progress,
                    color=theme.active_indicator_color,
                )

        # --- Urgent glow at screen edge (only when fully hidden) ---
        if hide_offset >= 1.0:
            for item, li in zip(items, layout, strict=True):
                if item.last_urgent > 0 and li.width > 0:
                    elapsed = now - item.last_urgent
                    opacity = compute_urgent_glow_opacity(
                        elapsed_us=elapsed,
                        glow_time_ms=theme.urgent_glow_time_ms,
                        pulse_ms=theme.urgent_glow_pulse_ms,
                    )
                    if opacity > 0:
                        color = self._cache.icon_color_for(item=item)
                        self._draw_urgent_glow(
                            cr=cr,
                            li=li,
                            icon_size=li.width,
                            icon_offset=icon_offset,
                            cross_size=(
                                frame.window_rect.h
                                if is_horizontal(pos=pos)
                                else frame.window_rect.w
                            ),
                            pos=pos,
                            theme=theme,
                            color=color,
                            opacity=opacity,
                        )

    @staticmethod
    def _apply_shelf_transform(
        cr: cairo.Context,
        pos: Position,
        width: int,
        height: int,
    ) -> None:
        """Apply Cairo transform so shelf drawing code always works as-if-bottom.

        The shelf code draws a horizontal bar at a given y, with rounded
        top corners and square bottom. After transform:
        - BOTTOM: no change
        - TOP: vertical flip (square edge at screen top)
        - LEFT: rotate so horizontal becomes vertical, square edge at left
        - RIGHT: rotate so horizontal becomes vertical, square edge at right
        """
        # Author shelf paths in (u, v), with u increasing along the row and
        # v increasing toward the edge. Let W and H be the window dimensions.
        #
        #   Dock edge     window x   window y     +u points   +v points
        #   ---------     --------   --------     ---------   ---------
        #   BOTTOM           u          v           right        down
        #   TOP              u        H - v         right        up
        #   LEFT           W - v        u           down         left
        #   RIGHT            v          u           down         right
        #
        # Both vertical docks keep item order from top to bottom. RIGHT needs
        # an axis swap to preserve that order while pointing +v toward the
        # right edge. Geometry mirrors the shelf interval for TOP and LEFT,
        # so shelf_as_bottom_y subtracts both the shelf's cross position and
        # its cross extent for those edges.
        if pos == Position.TOP:
            cr.translate(0, height)
            cr.scale(1, -1)
        elif pos == Position.LEFT:
            cr.translate(width, 0)
            cr.rotate(math.pi / 2)
        elif pos == Position.RIGHT:
            cr.transform(cairo.Matrix(0, 1, 1, 0, 0, 0))
        # BOTTOM: identity -- no transform needed

    def _update_hover_lighten(
        self, items: list[DockItem], hovered_id: str, theme: Theme
    ) -> None:
        """Update per-icon lighten values for hover highlight effect."""
        fade_frames = max(1, theme.active_time_ms // HOVER_LIGHTEN_FRAME_MS)
        hover_max = theme.hover_lighten
        step = hover_max / fade_frames
        active_ids = {item.desktop_id for item in items}

        for item in items:
            did = item.desktop_id
            current = self._hover_lighten.get(did, 0.0)
            if did == hovered_id:
                self._hover_lighten[did] = min(current + step, hover_max)
            elif current > 0:
                new_val = max(current - step, 0.0)
                if new_val > 0:
                    self._hover_lighten[did] = new_val
                else:
                    self._hover_lighten.pop(did, None)

        for did in list(self._hover_lighten):
            if did not in active_ids:
                del self._hover_lighten[did]

    def _update_slide_offsets(
        self,
        items: list[DockItem],
        layout: list[LayoutItem],
        icon_offset: float,
        *,
        layout_context: tuple[object, ...],
        follows_cursor: bool = False,
    ) -> None:
        """Detect items that changed position and set slide animation offsets."""
        new_positions: dict[str, float] = {}
        new_widths: dict[str, int] = {}
        for item, li in zip(items, layout, strict=True):
            new_positions[item.desktop_id] = li.x + icon_offset
            new_widths[item.desktop_id] = li.width

        if (
            self._slide_layout_context is not None
            and layout_context != self._slide_layout_context
        ):
            log.debug(
                "snap slide positions on layout context change: old=%s new=%s",
                self._slide_layout_context,
                layout_context,
            )
            self.slide_offsets.clear()
            self.prev_positions = new_positions
            self.prev_widths = new_widths
            self._slide_layout_context = layout_context
            return
        self._slide_layout_context = layout_context

        previous_ids = set(self.prev_positions)
        new_ids = set(new_positions)
        if previous_ids and previous_ids != new_ids:
            log.debug(
                "reset slide offsets on membership change: old=%s new=%s",
                sorted(previous_ids),
                sorted(new_ids),
            )
            self.slide_offsets.clear()
            self.prev_positions = new_positions
            self.prev_widths = new_widths
            return

        if self.prev_widths and self.prev_widths != new_widths:
            log.debug("snap slide positions on animated item width change")
            self.slide_offsets.clear()
            self.prev_positions = new_positions
            self.prev_widths = new_widths
            return

        # Drag and drop can clear the rendered offsets to snap into place.
        if not self.slide_offsets:
            self._slide_starts.clear()
        now_us = GLib.get_monotonic_time()
        for desktop_id, (started_us, initial_offset) in list(
            self._slide_starts.items()
        ):
            progress = (now_us - started_us) / SLIDE_DURATION_US
            offset = initial_offset * (1.0 - ease_out_cubic(progress))
            if abs(offset) < SLIDE_CLEAR_THRESHOLD:
                del self.slide_offsets[desktop_id]
                del self._slide_starts[desktop_id]
            else:
                self.slide_offsets[desktop_id] = offset

        # The hover layout already moves icons around the pointer.
        hover_only = follows_cursor and tuple(self.prev_positions) == tuple(
            new_positions
        )
        for desktop_id, new_x in () if hover_only else new_positions.items():
            old_x = self.prev_positions.get(desktop_id)
            if old_x is not None and abs(old_x - new_x) > SLIDE_MOVE_THRESHOLD:
                current_slide = self.slide_offsets.get(desktop_id, 0.0)
                offset = current_slide + (old_x - new_x)
                self.slide_offsets[desktop_id] = offset
                self._slide_starts[desktop_id] = (now_us, offset)
                log.debug(
                    "slide offset updated: id=%s old=%.2f new=%.2f offset=%.2f",
                    desktop_id,
                    old_x,
                    new_x,
                    self.slide_offsets[desktop_id],
                )

        if self.slide_offsets:
            summary = ", ".join(
                f"{desktop_id}={offset:.2f}"
                for desktop_id, offset in sorted(self.slide_offsets.items())
            )
            log.debug("active slide offsets: %s", summary)

        self.prev_positions = new_positions
        self.prev_widths = new_widths

    def _draw_icon(
        self,
        cr: cairo.Context,
        item: DockItem,
        config: Config,
        li: LayoutItem,
        base_size: int,
        x: float,
        y: float,
        lighten: float = 0.0,
        darken: float = 0.0,
        effect_scale: float = 1.0,
        angle: float = 0.0,
    ) -> None:
        """Draw a single dock icon at (x, y) with hover/click effects."""
        # The common path is "same icon object as last frame". Reuse the cached
        # source surface and rebuild only when the item presents a new icon key.
        source_surface = self._icon_surface_for_item(item=item)
        if source_surface is None:
            return

        scaled_size = base_size * li.scale * effect_scale
        icon_width = source_surface.get_width()
        icon_height = source_surface.get_height()

        # Recent-app icons are drawn at reduced opacity so they read as
        # visually distinct from pinned launchers.
        recent_opacity = RECENT_APPS_ICON_OPACITY if item.is_recent else 1.0

        if lighten <= 0 and darken <= 0 and recent_opacity >= 1.0:
            # Idle icons do not need a temporary effect surface. Paint the
            # cached source surface directly and reserve the extra allocation
            # and copy work for frames that actually apply hover/click effects.
            cr.save()
            cr.translate(x, y)
            self._rotate_icon(cr=cr, size=scaled_size, angle=angle)
            cr.scale(scaled_size / icon_width, scaled_size / icon_height)
            cr.set_source_surface(source_surface, 0, 0)
            cr.paint()
            cr.restore()
            return

        icon_surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, icon_width, icon_height)
        icon_cr = cairo.Context(icon_surface)
        icon_cr.set_source_surface(source_surface, 0, 0)
        icon_cr.paint()

        if lighten > 0:
            icon_cr.set_operator(cairo.OPERATOR_ADD)
            icon_cr.paint_with_alpha(lighten)

        if darken > 0:
            icon_cr.set_operator(cairo.OPERATOR_ATOP)
            icon_cr.set_source_rgba(0, 0, 0, darken)
            icon_cr.paint()

        cr.save()
        cr.translate(x, y)
        self._rotate_icon(cr=cr, size=scaled_size, angle=angle)
        cr.scale(scaled_size / icon_width, scaled_size / icon_height)
        cr.set_source_surface(icon_surface, 0, 0)
        cr.paint_with_alpha(recent_opacity)
        cr.restore()

    @staticmethod
    def _rotate_icon(cr: cairo.Context, size: float, angle: float) -> None:
        """Rotate around the center, fitting the icon inside its original bounds.

        Keeping the painted bounds stable avoids clipping at any dock edge and
        leaves launcher badges and progress bars anchored to the same square.
        """
        if angle == 0.0:
            return
        fit = 1.0 / (abs(math.cos(angle)) + abs(math.sin(angle)))
        cr.translate(size / 2, size / 2)
        cr.rotate(angle)
        cr.scale(fit, fit)
        cr.translate(-size / 2, -size / 2)

    def _draw_separator(
        self,
        cr: cairo.Context,
        item: DockItem,
        config: Config,
        theme: Theme,
        pos: Position,
        main_pos: float,
        cross_size: float,
        main_size: float,
        hide_cross: float = 0.0,
        bounce: float = 0.0,
        edge_origin: float = 0.0,
    ) -> None:
        style, invert_color = _separator_prefs(item=item, config=config)
        if style != STYLE_LINE:
            return

        render_main = max(main_size, 1.0)
        render_cross = float(config.icon_size)
        x, y = map_icon_position(
            pos=pos,
            main_pos=main_pos,
            cross_size=cross_size,
            edge_padding=dock_edge_padding(theme=theme),
            scaled_size=render_cross,
            hide_cross=hide_cross,
            bounce=bounce,
            edge_origin=edge_origin,
        )

        brightness = _brightness(theme.fill_start)
        use_dark = brightness > 0.5
        if invert_color:
            use_dark = not use_dark
        color = (0.0, 0.0, 0.0, 0.4) if use_dark else (1.0, 1.0, 1.0, 0.4)

        cr.save()
        cr.set_source_rgba(*color)
        cr.set_line_width(SEPARATOR_LINE_WIDTH_PX)

        if is_horizontal(pos=pos):
            line_x = x + render_main / 2.0
            cr.move_to(line_x, y + render_cross * SEPARATOR_LINE_START_RATIO)
            cr.line_to(line_x, y + render_cross * SEPARATOR_LINE_END_RATIO)
        else:
            line_y = y + render_main / 2.0
            cr.move_to(x + render_cross * SEPARATOR_LINE_START_RATIO, line_y)
            cr.line_to(x + render_cross * SEPARATOR_LINE_END_RATIO, line_y)

        cr.stroke()
        cr.restore()

    def _icon_surface_for_item(self, item: DockItem) -> cairo.ImageSurface | None:
        cached = self._cache.cached_icon_surface_for(item=item)
        if cached is not None:
            return cached
        surface = self._pixbuf_surface(pixbuf=cast(GdkPixbuf.Pixbuf, item.icon))
        if surface is None:
            self._cache.icon_surfaces.pop(item.desktop_id, None)
            return None
        return self._cache.store_icon_surface(item=item, surface=surface)

    @staticmethod
    def _pixbuf_surface(pixbuf: GdkPixbuf.Pixbuf | None) -> cairo.ImageSurface | None:
        if pixbuf is None:
            return None
        width = pixbuf.get_width()
        height = pixbuf.get_height()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        cr = cairo.Context(surface)
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
        cr.paint()
        return surface

    def _draw_active_glow(
        self,
        cr: cairo.Context,
        li: LayoutItem,
        icon_size: int,
        icon_offset: float,
        bg_y: float,
        bg_height: float,
        shelf_x: float,
        shelf_w: float,
        color: RGBA,
        shape: ActiveShape,
        glow_opacity: float,
    ) -> None:
        """Dispatch to the active-glow drawer matching ``shape``.

        Drawn in the shelf's transform space (always as-if-bottom). The
        alpha channel of ``color`` multiplies the per-shape gradient stops
        so themes can dial the effect down without touching opacity_ratio.
        """
        glow_x = li.x + icon_offset
        glow_width = icon_size * li.scale
        glow_pad = glow_width * ACTIVE_GLOW_PADDING_RATIO
        left = max(glow_x - glow_pad, shelf_x)
        right = min(glow_x + glow_width + glow_pad, shelf_x + shelf_w)
        if right <= left:
            return

        if shape is ActiveShape.RADIAL:
            self._draw_active_radial(
                cr=cr,
                left=left,
                right=right,
                bg_y=bg_y,
                bg_height=bg_height,
                color=color,
                glow_opacity=glow_opacity,
            )
        elif shape is ActiveShape.FLAT:
            self._draw_active_flat(
                cr=cr,
                left=left,
                right=right,
                bg_y=bg_y,
                bg_height=bg_height,
                color=color,
                glow_opacity=glow_opacity,
            )
        else:  # LINEAR (default)
            self._draw_active_linear(
                cr=cr,
                left=left,
                right=right,
                bg_y=bg_y,
                bg_height=bg_height,
                color=color,
                glow_opacity=glow_opacity,
            )

    @staticmethod
    def _draw_active_linear(
        cr: cairo.Context,
        left: float,
        right: float,
        bg_y: float,
        bg_height: float,
        color: RGBA,
        glow_opacity: float,
    ) -> None:
        """Vertical gradient: transparent at icon side, color at shelf bottom."""
        r, g, b, a = color
        gradient = cairo.LinearGradient(0, bg_y, 0, bg_y + bg_height)
        gradient.add_color_stop_rgba(0, r, g, b, 0.0)
        gradient.add_color_stop_rgba(1, r, g, b, glow_opacity * a)
        cr.rectangle(left, bg_y, right - left, bg_height)
        cr.set_source(gradient)
        cr.fill()

    @staticmethod
    def _draw_active_radial(
        cr: cairo.Context,
        left: float,
        right: float,
        bg_y: float,
        bg_height: float,
        color: RGBA,
        glow_opacity: float,
    ) -> None:
        """Radial halo centered behind the icon, fading to transparent at the edge."""
        r, g, b, a = color
        cx = (left + right) / 2.0
        cy = bg_y + bg_height / 2.0
        radius = max(right - left, bg_height) / 2.0
        gradient = cairo.RadialGradient(cx, cy, 0, cx, cy, radius)
        gradient.add_color_stop_rgba(0, r, g, b, glow_opacity * a)
        gradient.add_color_stop_rgba(1, r, g, b, 0.0)
        cr.rectangle(left, bg_y, right - left, bg_height)
        cr.set_source(gradient)
        cr.fill()

    @staticmethod
    def _draw_active_flat(
        cr: cairo.Context,
        left: float,
        right: float,
        bg_y: float,
        bg_height: float,
        color: RGBA,
        glow_opacity: float,
    ) -> None:
        """Flat color fill (no gradient) over the icon's shelf band."""
        r, g, b, a = color
        cr.rectangle(left, bg_y, right - left, bg_height)
        cr.set_source_rgba(r, g, b, glow_opacity * a)
        cr.fill()

    @staticmethod
    def _draw_urgent_glow(
        cr: cairo.Context,
        li: LayoutItem,
        icon_size: int,
        icon_offset: float,
        cross_size: float,
        pos: Position,
        theme: Theme,
        color: RGB,
        opacity: float,
    ) -> None:
        """Draw a pulsing radial glow at the screen edge for an urgent item.

        Positioned at the screen edge (where the dock hides into), centered
        on the item's main-axis position. Half the glow extends off-screen.
        Radial gradient: white center -> colored -> transparent.
        """
        glow_r = icon_size * theme.urgent_glow_size
        scaled_size = icon_size * li.scale
        main_center = li.x + icon_offset + scaled_size / 2
        r, g, b = color

        # Position glow center at screen edge, centered on item
        if pos == Position.BOTTOM:
            gx, gy = main_center, cross_size
        elif pos == Position.TOP:
            gx, gy = main_center, 0.0
        elif pos == Position.LEFT:
            gx, gy = 0.0, main_center
        else:  # RIGHT
            gx, gy = cross_size, main_center

        grad = cairo.RadialGradient(gx, gy, 0, gx, gy, glow_r)
        grad.add_color_stop_rgba(0, 1, 1, 1, 1.0)
        grad.add_color_stop_rgba(
            URGENT_GLOW_INNER_STOP,
            r,
            g,
            b,
            URGENT_GLOW_INNER_ALPHA,
        )
        grad.add_color_stop_rgba(
            URGENT_GLOW_OUTER_STOP,
            r,
            g,
            b,
            URGENT_GLOW_OUTER_ALPHA,
        )
        grad.add_color_stop_rgba(1.0, r, g, b, 0.0)

        cr.arc(gx, gy, glow_r, 0, 2 * math.pi)
        cr.set_source(grad)
        cr.paint_with_alpha(opacity)
        cr.new_path()

    @staticmethod
    def _draw_indicator(
        cr: cairo.Context,
        item: DockItem,
        li: LayoutItem,
        show_window_count_numbers: bool,
        base_size: int,
        main_pos: float,
        cross_size: float,
        hide_cross: float,
        theme: Theme,
        pos: Position,
        edge_origin: float = 0.0,
    ) -> None:
        """Draw running indicator(s) near the screen edge."""
        scaled_size = base_size * li.scale
        main_center = li.x + main_pos + scaled_size / 2
        edge_padding = dock_edge_padding(theme=theme)

        color = (
            theme.active_indicator_color if item.is_active else theme.indicator_color
        )
        # Count overlays draw their own brush (white text); set the indicator
        # color here so the count bar/dot rect path picks it up. The shape
        # drawers below override the source with either a flat fill or the
        # glow radial gradient.
        cr.set_source_rgba(*color)

        count = min(item.instance_count, theme.max_indicator_dots)
        radius = theme.indicator_radius
        spacing = radius * INDICATOR_SPACING_MULT

        # Resolve anchor point and orientation once for all positions
        horizontal = pos in (Position.BOTTOM, Position.TOP)
        if pos == Position.BOTTOM:
            cx, cy = main_center, cross_size - edge_padding / 2 + hide_cross
        elif pos == Position.TOP:
            cx, cy = main_center, edge_origin + edge_padding / 2 - hide_cross
        elif pos == Position.LEFT:
            cx, cy = edge_origin + edge_padding / 2 - hide_cross, main_center
        else:  # RIGHT
            cx, cy = cross_size - edge_padding / 2 + hide_cross, main_center

        if show_window_count_numbers and theme.indicator_style == IndicatorStyle.DASHES:
            count_cx, count_cy = _inset_count_indicator_anchor(
                cx=cx,
                cy=cy,
                cross_extent=_window_count_bar_height(
                    base_size=base_size,
                    radius=radius,
                ),
                radius=radius,
                pos=pos,
            )
            _draw_indicator_count_bar(
                cr=cr,
                cx=count_cx,
                cy=count_cy,
                count=item.instance_count,
                base_size=base_size,
                radius=radius,
            )
        elif show_window_count_numbers:
            count_cx, count_cy = _inset_count_indicator_anchor(
                cx=cx,
                cy=cy,
                cross_extent=_window_count_dot_height(
                    count=item.instance_count,
                    base_size=base_size,
                    radius=radius,
                ),
                radius=radius,
                pos=pos,
            )
            _draw_indicator_count_dots(
                cr=cr,
                cx=count_cx,
                cy=count_cy,
                count=item.instance_count,
                base_size=base_size,
                radius=radius,
            )
        else:
            drawer = _INDICATOR_DRAWERS.get(theme.indicator_style, _draw_indicator_dots)
            drawer(
                cr,
                cx,
                cy,
                radius,
                spacing,
                count,
                horizontal,
                color,
                theme.indicator_fill,
            )

    @staticmethod
    def _draw_badge(
        *,
        cr: cairo.Context,
        x: float,
        y: float,
        size: float,
        badge_count: int,
    ) -> None:
        padding_x = size * 0.10
        badge_height = max(size * 0.34, 14.0)
        cr.save()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        if badge_count <= 9:
            font_size = size * 0.20
        elif badge_count <= 99:
            font_size = size * 0.16
        else:
            font_size = size * 0.12
        cr.set_font_size(max(7.0, font_size))
        ext = cr.text_extents("99+" if badge_count > 99 else str(badge_count))
        badge_width = max(
            badge_height,
            ext.width + 2 * padding_x,
        )
        badge_x = x + size - badge_width - size * 0.02
        badge_y = y + size * 0.02
        cr.restore()

        draw_count_badge(
            cr=cr,
            x=badge_x,
            y=badge_y,
            width=badge_width,
            height=badge_height,
            badge_count=badge_count,
        )

    @staticmethod
    def _draw_progress(
        *,
        cr: cairo.Context,
        x: float,
        y: float,
        size: float,
        progress: float,
        color: RGB | RGBA,
    ) -> None:
        bar_width = size * 0.72
        bar_height = max(size * 0.10, 4.0)
        bar_x = x + (size - bar_width) / 2
        bar_y = y + size * 0.78
        draw_progress_bar(
            cr=cr,
            x=bar_x,
            y=bar_y,
            width=bar_width,
            height=bar_height,
            progress=progress,
            color=color,
        )
