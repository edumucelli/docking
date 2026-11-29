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

"""Dock placement, monitor choice, struts, barriers, and edge integration.

Why placement is its own module

The dock's visible behavior depends on more than its internal geometry. It also
has to answer platform-facing questions:

- which monitor should the dock attach to,
- where should the top-level window actually be moved,
- what screen space should be reserved for maximized windows,
- when should pointer barriers be updated,
- how should active-display mode follow the pointer between monitors.

Those concerns are related, but they are not interaction policy and they are
not rendering. This module owns that platform/placement layer.

What this module owns

DockPlacementController owns:

- monitor selection and monitor menu choices,
- realization-time positioning,
- monitor/screen signal tracking,
- deferred reposition scheduling,
- X11 strut application and clearing,
- pointer barrier updates,
- active-display polling.

It does not own:

- hover policy,
- tooltip/preview behavior,
- drag/drop behavior,
- item geometry,
- Cairo rendering.

Logical screen vs monitor geometry

Multi-monitor placement is the main reason this module exists. The dock must
distinguish:

- logical screen geometry
- individual monitor geometry
- current monitor workarea

ASCII example:

    logical screen
    +-----------------------------------------------+
    | monitor 0                 | monitor 1         |
    |                           |                   |
    |                           |                   |
    +-----------------------------------------------+

The dock may live on only one monitor, but X11 struts are expressed relative to
the logical screen edge. That mismatch is why placement and strut logic must be
coordinated carefully.

Workarea vs monitor bounds

Placement does not always use the same rectangle for both axes. Backends that
can distinguish foreign reservations from the dock's own reservation expose an
external workarea. That rectangle becomes the placement boundary on both axes.
Other backends retain the monitor/workarea split below.

Why:
- along the dock edge, the monitor edge matters,
- along the perpendicular axis, workarea may matter more so the dock avoids
  conflicting with reserved desktop areas.

For example:

    bottom dock on a monitor
      |
      +--> X spans monitor width
      +--> Y aligns to bottom edge

    left dock
      |
      +--> X aligns to left edge
      +--> Y spans workarea height

That split is subtle but important for correct monitor-edge behavior.

Placement sequence

The normal flow is:

    window realized
      |
      +--> attach screen signals
      +--> initialize pointer barrier backend if available
      +--> compute target monitor
      +--> move/resize dock window
      +--> set struts if appropriate
      +--> refresh input region
      +--> start active-display polling if enabled

Reposition scheduling

Monitor and scale changes often arrive in bursts. Repositioning immediately on
every signal can cause redundant work and more geometry churn than necessary.

So this module uses deferred reposition:

    monitors-changed / size-changed / scale-factor-changed
      |
      +--> schedule_reposition()
      |
      +--> one idle callback performs the actual reposition

That keeps placement responsive without making every platform signal a full dock
re-layout in place.

Struts and barriers

Two platform-facing edge integrations live here:

1. Struts
   Reserve workspace so maximized windows do not cover an always-visible dock.

2. Pointer barriers
   Improve edge interaction by helping the pointer stop at the intended edge in
   some environments.

They are grouped here because they both depend on the final resolved monitor
placement of the dock window.

Active-display mode

Active-display mode means:

    "follow the monitor the pointer is currently on"

This is intentionally a placement concern, not an interaction concern. The dock
rebinds itself to a different monitor when the pointer moves across displays.

The loop is:

    poll pointer monitor
      |
      +--> if active monitor changed:
              reposition dock
              refresh edge integrations

That is why active-display logic belongs here instead of in the event/hover
stack.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from docking.core.config import effective_edge_gap
from docking.core.layout import resting_content_extent
from docking.core.math import MAX_SIGNED_INT32
from docking.core.position import Position, aligned_main_axis_start, is_horizontal
from docking.core.theme import Theme
from docking.i18n import _
from docking.log import get_logger
from docking.platform.backends.base import (
    MonitorSnapshot,
    PlacementRequest,
    Rect,
    ReservationRequest,
    Size,
    SurfaceService,
)
from docking.ui.display import get_pointer_position, monitor_connector
from docking.ui.geometry import (
    DockCrossMetrics,
    compute_dock_cross_metrics,
    resting_dock_cross_extent,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from docking.core.config import Config
    from docking.core.items import DockItem
    from docking.ui.dock_window import DockWindow

log = get_logger(name="placement")


def measure_dock_surface(
    *, config: Config, theme: Theme, items: Sequence[DockItem]
) -> tuple[Theme, DockCrossMetrics, int]:
    """Measure the native surface and replace a theme that cannot fit it."""
    zoom = config.zoom_percent if config.zoom_enabled else 1.0

    def measure(candidate: Theme) -> tuple[DockCrossMetrics, int]:
        metrics = compute_dock_cross_metrics(
            icon_size=config.icon_size, zoom=zoom, theme=candidate, items=items
        )
        gap = effective_edge_gap(candidate, config)
        if metrics.surface_extent + gap > MAX_SIGNED_INT32:
            raise OverflowError("dock surface exceeds native window dimensions")
        return metrics, gap

    try:
        return theme, *measure(theme)
    except OverflowError as exc:
        log.warning("Invalid dock surface for theme %r: %s", config.theme, exc)
    fallback = Theme.load(icon_size=config.icon_size).with_opacity(config.transparency)
    try:
        return fallback, *measure(fallback)
    except OverflowError:
        # A user-provided default theme may fail placement as well.
        fallback = Theme().with_opacity(config.transparency)
        return fallback, *measure(fallback)


@dataclass(frozen=True)
class MonitorChoice:
    """One selectable monitor target for preferences and menus."""

    label: str
    index: int
    connector: str | None = None


class DockPlacementController:
    """Owns monitor selection, placement, struts, and pointer barriers."""

    def __init__(
        self,
        window: DockWindow,
        *,
        surface_service: SurfaceService,
    ) -> None:
        self._window = window
        self._surface = surface_service
        self._active_display_timer: int = 0
        self._active_monitor: Gdk.Monitor | None = None
        self._screen_signal_handlers: list[tuple[Gdk.Screen, int]] = []
        self._geometry_refresh_source: int = 0
        self._last_reservation_key: tuple[object, ...] | None = None
        self._last_reserved_extent: int | None = None
        self._reservation_cleared = False
        self._surface.set_external_workarea_changed_handler(self.schedule_reposition)

    def current_monitor_choice(self) -> int:
        """Current configured home monitor (-1=primary, >=0 specific monitor)."""
        display = self._window.get_display()
        if not display:
            return -1
        n_monitors = display.get_n_monitors()
        if n_monitors <= 0:
            return -1
        configured = self._monitor_for_connector(
            display=display,
            connector=self._window.config.monitor_connector,
        )
        if configured is not None:
            return self._monitor_index(display=display, monitor=configured)
        selected = int(self._window.config.monitor_index)
        if selected == -1:
            return self.primary_monitor_index()
        if selected < 0 or selected >= n_monitors:
            return self.primary_monitor_index()
        return selected

    def get_monitor_choices(self) -> list[MonitorChoice]:
        """Monitor choices with connector identity when GDK exposes it."""
        display = self._window.get_display()
        if not display:
            return []
        n_monitors = display.get_n_monitors()
        if n_monitors <= 0:
            return []

        primary = display.get_primary_monitor() or display.get_monitor(0)
        primary_idx = 0
        for idx in range(n_monitors):
            if display.get_monitor(idx) is primary:
                primary_idx = idx
                break

        choices: list[MonitorChoice] = []
        for idx in range(n_monitors):
            monitor = display.get_monitor(idx)
            if monitor is None:
                continue
            geom = monitor.get_geometry()
            connector = monitor_connector(display, idx)
            model = self._monitor_model(monitor)
            label = _("Display {display}: {width}x{height}").format(
                display=idx + 1,
                width=geom.width,
                height=geom.height,
            )
            if connector:
                label += f" - {connector}"
            elif model:
                label += f" - {model}"
            if idx == primary_idx:
                primary_label = _("Primary")
                label += f" ({primary_label})"
            choices.append(MonitorChoice(label=label, index=idx, connector=connector))
        return choices

    def primary_monitor_index(self) -> int:
        """Index of primary monitor, or zero as a stable fallback."""
        display = self._window.get_display()
        if not display:
            return 0
        n_monitors = display.get_n_monitors()
        if n_monitors <= 0:
            return 0
        primary = display.get_primary_monitor() or display.get_monitor(0)
        for idx in range(n_monitors):
            if display.get_monitor(idx) is primary:
                return idx
        return 0

    def on_realize(self, *_args: object) -> None:
        """Position dock and set struts after window is realized."""
        self.attach_screen_signals(self._window.get_screen())
        self._surface.on_realize(self._window)
        self.position_dock()
        self.set_struts()
        self._window.update_input_region()
        if self._window.config.active_display:
            self.start_active_display()

    def attach_screen_signals(self, screen: Gdk.Screen | None) -> None:
        self.disconnect_screen_signals()
        if screen is None:
            return
        self._screen_signal_handlers = [
            (
                screen,
                screen.connect("monitors-changed", self.on_screen_metrics_changed),
            ),
            (screen, screen.connect("size-changed", self.on_screen_metrics_changed)),
        ]

    def disconnect_screen_signals(self) -> None:
        for obj, handler_id in self._screen_signal_handlers:
            obj.disconnect(handler_id)
        self._screen_signal_handlers = []

    def on_screen_changed(
        self, _widget: Gtk.Widget, _previous_screen: Gdk.Screen | None
    ) -> None:
        self.attach_screen_signals(self._window.get_screen())
        self._last_reservation_key = None
        self._surface.refresh_external_workarea()
        self.schedule_reposition()

    def on_screen_metrics_changed(self, *_args: object) -> None:
        self._last_reservation_key = None
        self._surface.refresh_external_workarea()
        self.schedule_reposition()

    def on_scale_factor_changed(self, *_args: object) -> None:
        self.schedule_reposition()

    def schedule_reposition(self) -> None:
        if not self._window.get_realized():
            return
        if self._geometry_refresh_source:
            return
        self._geometry_refresh_source = GLib.idle_add(self.apply_scheduled_reposition)

    def apply_scheduled_reposition(self) -> bool:
        self._geometry_refresh_source = 0
        self.reposition()
        return False

    def on_destroy(self, *_args: object) -> None:
        refresh_source = self._geometry_refresh_source
        if refresh_source:
            GLib.source_remove(refresh_source)
            self._geometry_refresh_source = 0
        self.stop_active_display()
        self.disconnect_screen_signals()
        self._surface.set_external_workarea_changed_handler(None)

    def position_dock(self) -> None:
        """Position the dock window at the configured screen edge."""
        display = self._window.get_display()
        monitor = self._resolve_target_monitor(display=display)
        if monitor is None:
            return
        monitor_idx = self._monitor_index(display=display, monitor=monitor)
        geom = monitor.get_geometry()
        workarea = monitor.get_workarea()
        snapshot = self._monitor_snapshot(
            display=display,
            monitor=monitor,
            monitor_idx=monitor_idx,
        )
        external = self._external_workarea(snapshot)

        config = self._window.config
        theme, cross_metrics, gap = measure_dock_surface(
            config=config,
            theme=self._window.theme,
            items=self._window.model.visible_items(),
        )
        if theme is not self._window.theme:
            self._window.set_theme(theme)
        cross = cross_metrics.surface_extent
        pos = config.pos
        if external is not None:
            if is_horizontal(pos=pos):
                win_w, win_h = external.width, cross + gap
                win_x = external.x
                win_y = (
                    external.bottom - win_h if pos == Position.BOTTOM else external.y
                )
            else:
                win_w, win_h = cross + gap, external.height
                win_x = external.right - win_w if pos == Position.RIGHT else external.x
                win_y = external.y
        elif is_horizontal(pos=pos):
            win_w, win_h = geom.width, cross + gap
            win_x = geom.x
            win_y = (
                geom.y + geom.height - win_h if pos == Position.BOTTOM else workarea.y
            )
        else:
            win_w, win_h = cross + gap, workarea.height
            win_x = geom.x if pos == Position.LEFT else geom.x + geom.width - win_w
            win_y = workarea.y

        log.debug(
            "dock position: monitor=%s geom=(%d,%d %dx%d) workarea=(%d,%d %dx%d) "
            "external=%s win=(%d,%d) size=%dx%d cross=%d "
            "animation_headroom=%.1f",
            monitor_idx,
            geom.x,
            geom.y,
            geom.width,
            geom.height,
            workarea.x,
            workarea.y,
            workarea.width,
            workarea.height,
            external,
            win_x,
            win_y,
            win_w,
            win_h,
            cross,
            cross_metrics.animation_headroom,
        )
        self._surface.position_or_anchor(
            PlacementRequest(
                monitor=snapshot,
                position=pos,
                x=win_x,
                y=win_y,
                size=Size(width=win_w, height=win_h),
                gap=gap,
                keep_above=config.hide_mode != "always-behind",
            )
        )

        self.update_barrier()

    def set_struts(self, *, only_if_extent_changed: bool = False) -> None:
        """Reserve screen space for the dock via _NET_WM_STRUT_PARTIAL."""
        if not self._window.get_realized():
            return
        if self._window.config.hide_mode != "none":
            self.clear_struts()
            return

        extent = self._resting_reservation_extent()
        # Model notifications can repaint an applet without changing its size.
        if (
            only_if_extent_changed
            and self._last_reservation_key is not None
            and extent == self._last_reserved_extent
        ):
            return
        display = self._window.get_display()
        monitor = self._resolve_target_monitor(display=display)
        if monitor is None:
            self._last_reserved_extent = None
            return
        monitor_idx = self._monitor_index(display=display, monitor=monitor)
        snapshot = self._monitor_snapshot(
            display=display,
            monitor=monitor,
            monitor_idx=monitor_idx,
        )
        external = self._external_workarea(snapshot)
        icon_size = self._window.config.icon_size
        gap = effective_edge_gap(self._window.theme, self._window.config)
        # A bottom dock illustrates why placement and reservation need
        # separate sizes. The surface spans the placement area's full width
        # and has enough cross-axis headroom for zoom and bounce. The
        # reservation stays at the resting thickness plus the configured gap.
        #
        #   +--------------------------------------------------+
        #   |         headroom inside the GTK surface          |
        #   |            +---- requested span ---+             |
        #   |            |   [ A ] [ B ] [ C ]   |             |
        #   |            |     configured gap    |             |
        #   +------------+-----------------------+-------------+ external edge
        #                foreign inset (if present)
        #   ---------------------------------------------------- monitor edge
        #
        # The partial reservation span shown here is available when the
        # backend supplies an external workarea and supports partial spans.
        # Report the foreign inset separately so a backend can express the
        # reservation relative to the monitor edge without adding it twice.
        strut_height = (
            resting_dock_cross_extent(
                icon_size=icon_size,
                theme=self._window.theme,
            )
            + gap
        )

        edge_offset = self._edge_offset(
            monitor=snapshot.geometry,
            external=external,
            position=self._window.config.pos,
        )
        span_start, span_end = self._reservation_span(
            external=external,
            position=self._window.config.pos,
            extent=extent,
        )
        request = ReservationRequest(
            monitor=snapshot,
            position=self._window.config.pos,
            thickness=strut_height,
            edge_offset=edge_offset,
            span_start=span_start,
            span_end=span_end,
        )
        key = self._reservation_key(request)
        if key != self._last_reservation_key or self._reservation_cleared:
            self._surface.set_reservation(request)
        self._last_reservation_key = key
        self._last_reserved_extent = extent
        self._reservation_cleared = False

    def update_barrier(self) -> None:
        """Create or destroy the pointer barrier based on autohide state."""
        position = self._window.config.pos
        if self._window.config.hide_mode in ("none", "always-on-top", "always-behind"):
            self._surface.update_pointer_barrier(
                monitor=None,
                position=position,
                enabled=False,
            )
            return
        display = self._window.get_display()
        monitor = self._resolve_target_monitor(display=display)
        if monitor is None:
            self._surface.update_pointer_barrier(
                monitor=None,
                position=position,
                enabled=False,
            )
            return
        config = self._window.config
        snapshot = self._monitor_snapshot(
            display=display,
            monitor=monitor,
            monitor_idx=self._monitor_index(display=display, monitor=monitor),
        )
        self._surface.update_pointer_barrier(
            monitor=snapshot,
            position=position,
            enabled=not (
                self._window.autohide.shortcut_only
                and self._window.session_backend.capabilities.supports_pointer_barrier
            ),
            pressure_callback=self._on_barrier_pressure
            if config.pressure_reveal_enabled
            else None,
            pressure_threshold=config.pressure_threshold,
        )

    def _on_barrier_pressure(self) -> None:
        """Reveal the dock when accumulated barrier pressure exceeds threshold."""
        autohide = getattr(self._window, "autohide", None)
        if autohide is None:
            return
        autohide.on_mouse_enter()

    def clear_struts(self) -> None:
        """Remove strut reservation by setting all struts to zero."""
        if self._reservation_cleared:
            return
        self._surface.clear_reservation()
        self._last_reservation_key = None
        self._last_reserved_extent = None
        self._reservation_cleared = True

    def update_struts(self) -> None:
        """Refresh struts and barrier after autohide toggle."""
        self.set_struts()
        self.update_barrier()

    def refresh_pressure_handler(self) -> None:
        """Refresh pointer-barrier pressure settings from current config."""
        self.update_barrier()

    def start_active_display(self) -> None:
        """Start polling cursor position for active display tracking."""
        if self._active_display_timer:
            return
        self._active_display_timer = GLib.timeout_add_seconds(
            2, self._poll_active_display
        )

    def stop_active_display(self) -> None:
        """Stop active display polling."""
        if self._active_display_timer:
            GLib.source_remove(self._active_display_timer)
            self._active_display_timer = 0

    def reposition(self) -> None:
        """Re-layout after position change -- reposition window, struts, input."""
        self._window.invalidate_current_geometry_frame()
        self.position_dock()
        self.set_struts()
        self._window.update_input_region()
        self._window.drawing_area.queue_draw()
        if self._window.dodge_monitor is not None:
            self._window.dodge_monitor.evaluate_now()

    def _poll_active_display(self) -> bool:
        """Poll cursor position and move dock to the monitor under cursor."""
        display = self._window.get_display()
        if not display:
            return True
        n_monitors = display.get_n_monitors()
        pos = get_pointer_position(display)
        if pos is None:
            log.debug("active-display poll: no pointer position available")
            return True
        monitor_summaries: list[str] = []
        for idx in range(n_monitors):
            candidate = display.get_monitor(idx)
            if candidate is None:
                monitor_summaries.append(f"{idx}=<none>")
                continue
            geom = candidate.get_geometry()
            monitor_summaries.append(
                f"{idx}=({geom.x},{geom.y} {geom.width}x{geom.height})"
            )
        monitor = display.get_monitor_at_point(pos.x, pos.y)
        resolved_idx = self._monitor_index(display=display, monitor=monitor)
        active_idx = self._monitor_index(display=display, monitor=self._active_monitor)
        log.debug(
            "active-display poll: pointer=(%d,%d) monitors=%d [%s] "
            "resolved=%s previous=%s",
            pos.x,
            pos.y,
            n_monitors,
            ", ".join(monitor_summaries),
            resolved_idx,
            active_idx,
        )
        if monitor is not None and monitor != self._active_monitor:
            self._active_monitor = monitor
            log.debug("active-display poll: switching to monitor=%s", resolved_idx)
            self.reposition()
            return True
        return True

    def _resolve_target_monitor(self, display: Gdk.Display) -> Gdk.Monitor | None:
        """Resolve configured monitor, falling back to primary monitor."""
        if self._window.config.active_display and self._active_monitor is not None:
            return self._active_monitor

        n_monitors = display.get_n_monitors()
        if n_monitors <= 0:
            return None

        configured = self._monitor_for_connector(
            display=display,
            connector=self._window.config.monitor_connector,
        )
        if configured is not None:
            return configured

        selected = int(self._window.config.monitor_index)
        if 0 <= selected < n_monitors:
            monitor = display.get_monitor(selected)
            if monitor is not None:
                return monitor

        return display.get_primary_monitor() or display.get_monitor(0)

    @staticmethod
    def _monitor_index(
        *, display: Gdk.Display | None, monitor: Gdk.Monitor | None
    ) -> int:
        if display is None or monitor is None:
            return -1
        n_monitors = display.get_n_monitors()
        for idx in range(n_monitors):
            if display.get_monitor(idx) is monitor:
                return idx
        return -1

    @classmethod
    def _monitor_for_connector(
        cls, *, display: Gdk.Display, connector: str | None
    ) -> Gdk.Monitor | None:
        if not connector:
            return None
        try:
            n_monitors = display.get_n_monitors()
        except Exception:
            return None
        for idx in range(n_monitors):
            monitor = display.get_monitor(idx)
            if monitor is not None and monitor_connector(display, idx) == connector:
                return monitor
        return None

    @staticmethod
    def _monitor_model(monitor: Gdk.Monitor) -> str | None:
        text = str(monitor.get_model() or "").strip()
        return text or None

    def _monitor_snapshot(
        self,
        *,
        display: Gdk.Display | None,
        monitor: Gdk.Monitor,
        monitor_idx: int,
    ) -> MonitorSnapshot:
        geom = monitor.get_geometry()
        workarea = monitor.get_workarea()
        primary = (
            display is not None
            and (display.get_primary_monitor() or display.get_monitor(0)) is monitor
        )
        return MonitorSnapshot(
            index=monitor_idx,
            geometry=Rect(
                x=geom.x,
                y=geom.y,
                width=geom.width,
                height=geom.height,
            ),
            workarea=Rect(
                x=workarea.x,
                y=workarea.y,
                width=workarea.width,
                height=workarea.height,
            ),
            scale=self._window.get_scale_factor(),
            primary=primary,
            name=self._monitor_model(monitor),
            connector=monitor_connector(display, monitor_idx),
        )

    def _external_workarea(self, monitor: MonitorSnapshot) -> Rect | None:
        external = self._surface.external_workarea(monitor)
        if not isinstance(external, Rect):
            return None
        if external.width <= 0 or external.height <= 0:
            log.warning("ignored unusable external workarea: %s", external)
            return None
        return external

    @staticmethod
    def _edge_offset(
        *, monitor: Rect, external: Rect | None, position: Position
    ) -> int:
        if external is None:
            return 0
        return max(
            0,
            {
                Position.TOP: external.y - monitor.y,
                Position.BOTTOM: monitor.bottom - external.bottom,
                Position.LEFT: external.x - monitor.x,
                Position.RIGHT: monitor.right - external.right,
            }[position],
        )

    def _resting_reservation_extent(self) -> int:
        theme = self._window.theme
        content_extent = resting_content_extent(
            self._window.model.visible_items(),
            self._window.config.icon_size,
            float(theme.horizontal_padding) + 2 * max(0.0, float(theme.stroke_width)),
            float(theme.item_padding),
        )
        return max(1, math.ceil(content_extent))

    def _reservation_span(
        self, *, external: Rect | None, position: Position, extent: int
    ) -> tuple[int | None, int | None]:
        if external is None:
            return None, None
        horizontal = is_horizontal(pos=position)
        available_start = external.x if horizontal else external.y
        available_extent = external.width if horizontal else external.height
        reserved_extent = min(available_extent, extent)
        span_start = math.floor(
            available_start
            + aligned_main_axis_start(
                available=available_extent,
                extent=reserved_extent,
                alignment=self._window.config.dock_alignment,
            )
        )
        return span_start, span_start + reserved_extent

    @staticmethod
    def _reservation_key(request: ReservationRequest) -> tuple[object, ...]:
        monitor = request.monitor
        return (
            monitor.index,
            monitor.geometry,
            monitor.scale,
            request.position,
            request.thickness,
            request.edge_offset,
            request.span_start,
            request.span_end,
        )
