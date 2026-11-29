"""Install the motion frame stream in the pinned Docking guest package."""

# Exact snippets from the archived package preserve its source-matching checks.
# ruff: noqa: E501

import ast
import json
from pathlib import Path

path = Path("/usr/lib/docking/python/docking/ui/renderer.py")
source = path.read_text()


def replace(old, new):
    global source
    assert source.count(old) == 1, old
    source = source.replace(old, new)


replace(
    "class DockRenderer:",
    "from docking.ui.browser_paint import BrowserPaint\n\n\nclass DockRenderer:",
)
replace(
    "        self._ink = (ctypes.c_int * 4)()",
    "        self._ink = (ctypes.c_int * 4)()\n        self._browser_paint = BrowserPaint()",
)
replace(
    "        alloc = widget.get_allocation()\n        width, height = alloc.width, alloc.height",
    "        if self._browser_paint.publish(self, cr, widget, frame, config, theme, state):\n"
    "            return\n        alloc = widget.get_allocation()\n        width, height = alloc.width, alloc.height",
)
replace(
    """        if cached is not None:
            return cached
        surface = self._pixbuf_surface""",
    """        if cached is not None:
            if self._browser_paint.connection:
                self._browser_paint.add_image_ref(cached)
            return cached
        surface = self._pixbuf_surface""",
)
replace(
    """        return self._cache.store_icon_surface(item=item, surface=surface)""",
    """        if self._browser_paint.connection:
            self._browser_paint.add_image_ref(surface)
        return self._cache.store_icon_surface(item=item, surface=surface)""",
)
start = source.index(
    "        icon_surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, icon_width, icon_height)"
)
end = source.index("        cr.save()\n", start)
old = source[start:end]
replacement = (
    "        if self._browser_paint.connection and darken <= 0:\n"
    "            icon_surface = self._browser_paint.effect_surface(source_surface, lighten)\n"
    "        else:\n"
)
replace(
    old,
    replacement
    + "".join(
        "    " + line if line.strip() else line
        for line in old.splitlines(keepends=True)
    ),
)

compile(source, str(path), "exec")
path.write_text(source)


path = Path("/usr/lib/docking/python/docking/ui/input_controller.py")
source = path.read_text()
replace(
    "class DockInputController:",
    "from types import SimpleNamespace\n\n\nclass DockInputController:",
)
replace(
    "        self._window = window\n",
    "        self._window = window\n        self._browser_button_down = False\n        window.renderer._browser_paint.direct_handler = self._direct_hover\n",
)
replace(
    "    def _on_motion(self, widget: Gtk.DrawingArea, event: Gdk.EventMotion) -> bool:\n",
    (
        "    def _direct_hover(self, x, y):\n"
        "        window = self._window\n"
        "        if (self._browser_button_down or self.dnd.drag_index >= 0 or\n"
        "                window.autohide.enabled or Gtk.grab_get_current() is not None):\n"
        "            return False\n"
        "        widget = window.drawing_area\n"
        "        origin_y = 540 - widget.get_allocation().height\n"
        "        frame = window.current_interaction_frame()\n"
        "        if frame is None or not frame.cursor_rect.contains(x, y - origin_y):\n"
        "            return False\n"
        "        self._route_motion(widget, SimpleNamespace(x=x, y=y-origin_y, x_root=x, y_root=y), schedule=False)\n"
        "        return True\n"
        "\n"
        "    def _on_motion(self, widget: Gtk.DrawingArea, event: Gdk.EventMotion) -> bool:\n"
        "        browser = self._window.renderer._browser_paint\n"
        "        browser.native_moves += 1\n"
        "        if (browser.direct_active and not self._browser_button_down and\n"
        "                self.dnd.drag_index < 0 and Gtk.grab_get_current() is None and\n"
        "                browser.can_route(event.x_root, event.y_root)):\n"
        "            browser.native_skipped += 1\n"
        "            return False\n"
        "        return self._route_motion(widget, event)\n"
        "\n"
        "    def _route_motion(self, widget: Gtk.DrawingArea, event: Gdk.EventMotion, *, schedule=True) -> bool:\n"
    ),
)
replace(
    """        # GTK already coalesces invalidations into its next frame.
        widget.queue_draw()""",
    """        if schedule:
            widget.queue_draw()""",
)
replace(
    """        window.clear_scheduled_redraw()
        hide_offset""",
    """        browser = window.renderer._browser_paint
        browser.consume_hover()
        window.clear_scheduled_redraw()
        hide_offset""",
)
replace(
    """        self._click_x = event.x
        self._click_y = event.y""",
    """        self._browser_button_down = True
        self._window.renderer._browser_paint.direct_active = False
        self._click_x = event.x
        self._click_y = event.y""",
)
replace(
    """    def _on_button_release(
        self, _widget: Gtk.DrawingArea, event: Gdk.EventButton
    ) -> bool:
        window = self._window""",
    """    def _on_button_release(
        self, _widget: Gtk.DrawingArea, event: Gdk.EventButton
    ) -> bool:
        self._browser_button_down = False
        window = self._window""",
)
compile(source, str(path), "exec")
path.write_text(source)


from pathlib import Path


def with_geometry_cache(source):
    target = """        return _build_cached_geometry_frame(
            items=list(inputs.items),"""
    assert source.count(target) == 1
    source = source.replace(
        target,
        (
            '        browser = getattr(getattr(self._window, "renderer", None), "_browser_paint", None)\n'
            "        key = None\n"
            "        if (\n"
            "            browser is not None and browser.cache_geometry\n"
            "            and inputs.config.pos == Position.BOTTOM and inputs.config.dock_alignment == 0.5\n"
            "            and inputs.window_w == 960 and inputs.autohide_state is None\n"
            "            and inputs.hide_offset == 0 and inputs.zoom_progress == 1\n"
            "            and inputs.drop_insert_index < 0 and inputs.pointer_reveal_enabled\n"
            "            and not inputs.constrain_main_axis and 0 <= inputs.cursor_main < inputs.window_w\n"
            "            and inputs.cursor_main.is_integer()\n"
            "        ):\n"
            "            scope = (\n"
            "                inputs.window_h, inputs.theme, inputs.config.icon_size,\n"
            "                inputs.config.zoom_enabled, inputs.config.zoom_percent,\n"
            "                effective_edge_gap(inputs.theme, inputs.config),\n"
            "                tuple((id(item), item.main_size, item.insert_factor, item.allow_zoom) for item in inputs.items),\n"
            "            )\n"
            "            if scope != browser.geometry_scope:\n"
            "                browser.geometry_scope = scope\n"
            "                browser.geometry_frames.clear()\n"
            "            key = inputs.cursor_main\n"
            "            browser.geometry_eligible += 1\n"
            "            frame = browser.geometry_frames.get(key)\n"
            "            if frame is not None:\n"
            "                browser.geometry_hits += 1\n"
            "                return frame\n"
            "        frame = _build_cached_geometry_frame(\n"
            "            items=list(inputs.items),"
        ),
    )
    target = """            zoom_cache=self._zoom_cache,
        )"""
    assert source.count(target) == 1
    return source.replace(
        target,
        target
        + """
        if key is not None:
            browser.geometry_frames[key] = frame
        return frame""",
    )


if __name__ == "__main__":
    path = Path("/usr/lib/docking/python/docking/ui/geometry.py")
    result = with_geometry_cache(path.read_text())
    compile(result, str(path), "exec")
    path.write_text(result)


from pathlib import Path

path = Path("/usr/lib/docking/python/docking/ui/renderer.py")
source = path.read_text()


def edit(before, after):
    global source
    assert source.count(before) == 1, before
    source = source.replace(before, after)


edit(
    "        items = [item_geometry.item for item_geometry in frame.item_geometries]\n",
    (
        "        items = [item_geometry.item for item_geometry in frame.item_geometries]\n"
        "        if self._browser_paint.icon_ops is not None and any(\n"
        "            _is_separator_item(item) or item.is_recent or item.is_running or\n"
        "            item.badge_visible or item.progress_visible for item in items\n"
        "        ):\n"
        "            self._browser_paint.icon_ops = None\n"
    ),
)
edit(
    """        now = GLib.get_monotonic_time()
        for i, (item, li) in enumerate(zip(items, layout, strict=True)):""",
    (
        "        now = GLib.get_monotonic_time()\n"
        "        if self._browser_paint.icon_ops is not None and any(\n"
        "            item.last_clicked > 0 and now - item.last_clicked < theme.click_time_ms * 1000\n"
        "            for item in items\n"
        "        ):\n"
        "            self._browser_paint.icon_ops = None\n"
        "        for i, (item, li) in enumerate(zip(items, layout, strict=True)):"
    ),
)
edit(
    """            cr.save()
            cr.translate(x, y)
            self._rotate_icon(cr=cr, size=scaled_size, angle=angle)""",
    """            if self._browser_paint.add_icon_op(self, source_surface, x, y, scaled_size, angle):
                return
            cr.save()
            cr.translate(x, y)
            self._rotate_icon(cr=cr, size=scaled_size, angle=angle)""",
)
edit(
    """        cr.save()
        cr.translate(x, y)
        self._rotate_icon(cr=cr, size=scaled_size, angle=angle)""",
    """        if self._browser_paint.add_icon_op(self, icon_surface, x, y, scaled_size, angle):
            return
        cr.save()
        cr.translate(x, y)
        self._rotate_icon(cr=cr, size=scaled_size, angle=angle)""",
)
compile(source, str(path), "exec")
path.write_text(source)


from pathlib import Path

path = Path("/usr/lib/docking/python/docking/ui/preview.py")
source = path.read_text()


def apply(before, after):
    global source
    assert source.count(before) == 1, before
    source = source.replace(before, after)


apply("class PreviewPopup(", "_browser_preview_fix = True\n\n\nclass PreviewPopup(")
apply(
    """        self._cancel_hide_timer()
        log.debug("preview: scheduling hide in %sms", PREVIEW_HIDE_DELAY_MS)""",
    """        self._cancel_hide_timer()
        if _browser_preview_fix and not self.get_visible():
            return
        log.debug("preview: scheduling hide in %sms", PREVIEW_HIDE_DELAY_MS)""",
)
apply(
    """        if not self._autohide:
            return
        if self._pointer_inside_dock and self._pointer_inside_dock():""",
    """        if not self._autohide or (_browser_preview_fix and not self._autohide.enabled):
            return
        if self._pointer_inside_dock and self._pointer_inside_dock():""",
)
compile(source, str(path), "exec")
path.write_text(source)


path = Path("/usr/lib/docking/python/docking/ui/input_controller.py")
source = path.read_text()
source = source.replace(
    "class DockInputController:",
    "_browser_reservation_fix = True\n\n\nclass DockInputController:",
)
start = source.index("    def _on_model_changed(")
line = "        window.placement.set_struts()"
assert source[start:].count(line) == 1
source = source[:start] + source[start:].replace(
    line,
    "        window.placement.set_struts(only_if_extent_changed=_browser_reservation_fix)",
)
compile(source, str(path), "exec")
path.write_text(source)

path = path.with_name("placement.py")
source = path.read_text()
before = "        self._reservation_cleared = False\n        self._surface.set_external_workarea_changed_handler("
assert source.count(before) == 1
source = source.replace(
    before, "        self._last_reserved_extent: int | None = None\n" + before
)


def rewrite_method(start, end, body):
    global source
    first = source.index(start)
    source = source[:first] + body + source[source.index(end, first) :]


rewrite_method(
    "    def set_struts(",
    "    def update_barrier(",
    (
        "    def set_struts(self, *, only_if_extent_changed: bool = False) -> None:\n"
        '        """Reserve screen space for the dock via _NET_WM_STRUT_PARTIAL."""\n'
        "        if not self._window.get_realized():\n"
        "            return\n"
        '        if self._window.config.hide_mode != "none":\n'
        "            self.clear_struts()\n"
        "            return\n"
        "\n"
        "        extent = self._resting_reservation_extent()\n"
        "        # Model notifications can repaint an applet without changing its size.\n"
        "        if (\n"
        "            only_if_extent_changed\n"
        "            and self._last_reservation_key is not None\n"
        "            and extent == self._last_reserved_extent\n"
        "        ):\n"
        "            return\n"
        "        display = self._window.get_display()\n"
        "        monitor = self._resolve_target_monitor(display=display)\n"
        "        if monitor is None:\n"
        "            self._last_reserved_extent = None\n"
        "            return\n"
        "        monitor_idx = self._monitor_index(display=display, monitor=monitor)\n"
        "        snapshot = self._monitor_snapshot(\n"
        "            display=display,\n"
        "            monitor=monitor,\n"
        "            monitor_idx=monitor_idx,\n"
        "        )\n"
        "        external = self._external_workarea(snapshot)\n"
        "        icon_size = self._window.config.icon_size\n"
        "        gap = effective_edge_gap(self._window.theme, self._window.config)\n"
        "        # A bottom dock illustrates why placement and reservation need\n"
        "        # separate sizes. The surface spans the placement area's full width\n"
        "        # and has enough cross-axis headroom for zoom and bounce. The\n"
        "        # reservation stays at the resting thickness plus the configured gap.\n"
        "        #\n"
        "        #   +--------------------------------------------------+\n"
        "        #   |         headroom inside the GTK surface          |\n"
        "        #   |            +---- requested span ---+             |\n"
        "        #   |            |   [ A ] [ B ] [ C ]   |             |\n"
        "        #   |            |     configured gap    |             |\n"
        "        #   +------------+-----------------------+-------------+ external edge\n"
        "        #                foreign inset (if present)\n"
        "        #   ---------------------------------------------------- monitor edge\n"
        "        #\n"
        "        # The partial reservation span shown here is available when the\n"
        "        # backend supplies an external workarea and supports partial spans.\n"
        "        # Report the foreign inset separately so a backend can express the\n"
        "        # reservation relative to the monitor edge without adding it twice.\n"
        "        strut_height = (\n"
        "            resting_dock_cross_extent(\n"
        "                icon_size=icon_size,\n"
        "                theme=self._window.theme,\n"
        "            )\n"
        "            + gap\n"
        "        )\n"
        "\n"
        "        edge_offset = self._edge_offset(\n"
        "            monitor=snapshot.geometry,\n"
        "            external=external,\n"
        "            position=self._window.config.pos,\n"
        "        )\n"
        "        span_start, span_end = self._reservation_span(\n"
        "            external=external,\n"
        "            position=self._window.config.pos,\n"
        "            extent=extent,\n"
        "        )\n"
        "        request = ReservationRequest(\n"
        "            monitor=snapshot,\n"
        "            position=self._window.config.pos,\n"
        "            thickness=strut_height,\n"
        "            edge_offset=edge_offset,\n"
        "            span_start=span_start,\n"
        "            span_end=span_end,\n"
        "        )\n"
        "        key = self._reservation_key(request)\n"
        "        if key != self._last_reservation_key or self._reservation_cleared:\n"
        "            self._surface.set_reservation(request)\n"
        "        self._last_reservation_key = key\n"
        "        self._last_reserved_extent = extent\n"
        "        self._reservation_cleared = False\n"
        "\n"
    ),
)

rewrite_method(
    "    def clear_struts(",
    "    def update_struts(",
    (
        "    def clear_struts(self) -> None:\n"
        '        """Remove strut reservation by setting all struts to zero."""\n'
        "        if self._reservation_cleared:\n"
        "            return\n"
        "        self._surface.clear_reservation()\n"
        "        self._last_reservation_key = None\n"
        "        self._last_reserved_extent = None\n"
        "        self._reservation_cleared = True\n"
        "\n"
    ),
)

rewrite_method(
    "    def _reservation_span(",
    "    @staticmethod\n    def _reservation_key(",
    (
        "    def _resting_reservation_extent(self) -> int:\n"
        "        theme = self._window.theme\n"
        "        content_extent = resting_content_extent(\n"
        "            self._window.model.visible_items(),\n"
        "            self._window.config.icon_size,\n"
        "            float(theme.horizontal_padding) + 2 * max(0.0, float(theme.stroke_width)),\n"
        "            float(theme.item_padding),\n"
        "        )\n"
        "        return max(1, math.ceil(content_extent))\n"
        "\n"
        "    def _reservation_span(\n"
        "        self, *, external: Rect | None, position: Position, extent: int\n"
        "    ) -> tuple[int | None, int | None]:\n"
        "        if external is None:\n"
        "            return None, None\n"
        "        horizontal = is_horizontal(pos=position)\n"
        "        available_start = external.x if horizontal else external.y\n"
        "        available_extent = external.width if horizontal else external.height\n"
        "        reserved_extent = min(available_extent, extent)\n"
        "        span_start = math.floor(\n"
        "            available_start\n"
        "            + aligned_main_axis_start(\n"
        "                available=available_extent,\n"
        "                extent=reserved_extent,\n"
        "                alignment=self._window.config.dock_alignment,\n"
        "            )\n"
        "        )\n"
        "        return span_start, span_start + reserved_extent\n"
        "\n"
    ),
)

compile(source, str(path), "exec")
path.write_text(source)


path = Path("/usr/lib/docking/python/docking/ui/input_controller.py")
source = path.read_text()

replace(
    "class DockInputController:",
    "_browser_tooltip_position = True\n\n\nclass DockInputController:",
)
replace(
    "        self._click_button: int = 0\n",
    "        self._click_button: int = 0\n        self._hover_window_position = None\n",
)
replace(
    "        self._disconnect_model()\n",
    "        self._disconnect_model()\n        self._hover_window_position = None\n",
)
replace(
    '            (self._window, "destroy", self._on_destroy),',
    """            (self._window, "configure-event", self._forget_hover_window_position),
            (self._window, "notify::scale-factor", self._forget_hover_window_position),
            (self._window, "unrealize", self._forget_hover_window_position),
            (self._window, "destroy", self._on_destroy),""",
)
replace(
    "    def _on_destroy(self,",
    """    def _forget_hover_window_position(self, *_args):
        self._hover_window_position = None
        return False

    def _on_destroy(self,""",
)
replace(
    """            window_pos = _x11_event_window_position(window, event)
            if window_pos is not None:
                window.hover.update(cursor_main, frame=frame, window_pos=window_pos)""",
    """            window_pos = _x11_event_window_position(window, event)
            self._hover_window_position = window_pos
            if window_pos is not None:
                window.hover.update(cursor_main, frame=frame, window_pos=window_pos)""",
)
replace(
    """            cursor_main = event.x if is_horizontal(pos=window.config.pos) else event.y
            window.hover.update(cursor_main, frame=frame)""",
    (
        "            cursor_main = event.x if is_horizontal(pos=window.config.pos) else event.y\n"
        "            window_pos = _x11_event_window_position(window, event)\n"
        "            self._hover_window_position = window_pos\n"
        "            if _browser_tooltip_position and window_pos is not None:\n"
        "                window.hover.update(cursor_main, frame=frame, window_pos=window_pos)\n"
        "            else:\n"
        "                window.hover.update(cursor_main, frame=frame)"
    ),
)
replace(
    """            window.hover.update(cursor_main)
        window.schedule_redraw()""",
    """            if _browser_tooltip_position and self._hover_window_position is not None:
                window.hover.update(cursor_main, window_pos=self._hover_window_position)
            else:
                window.hover.update(cursor_main)
        window.schedule_redraw()""",
)

compile(source, str(path), "exec")
path.write_text(source)


path = Path("/usr/lib/docking/python/docking/ui/input_controller.py")
source = path.read_text()

replace(
    "class DockInputController:",
    "from time import thread_time_ns\n\n\n_browser_model_frame = True\n\n\nclass DockInputController:",
)
replace(
    """    def _on_model_changed(self) -> None:
        window = self._window
        window.invalidate_current_geometry_frame()""",
    """    def _on_model_changed(self) -> None:
        window = self._window
        browser = window.renderer._browser_paint
        started = thread_time_ns()
        was_hovering = window.hover.hovered_item is not None
        window.invalidate_current_geometry_frame()""",
)
replace(
    """        window.placement.set_struts(only_if_extent_changed=_browser_reservation_fix)
        window.update_input_region()""",
    """        window.placement.set_struts(only_if_extent_changed=_browser_reservation_fix)
        frame = None
        if _browser_model_frame:
            frame = window.current_or_build_geometry_frame()
            window.update_input_region(frame=frame)
        else:
            window.update_input_region()""",
)
replace(
    """            if _browser_tooltip_position and self._hover_window_position is not None:
                window.hover.update(cursor_main, window_pos=self._hover_window_position)
            else:
                window.hover.update(cursor_main)
        window.schedule_redraw()""",
    (
        "            if _browser_model_frame:\n"
        "                if window.autohide.enabled:\n"
        "                    frame = window.current_or_build_geometry_frame()\n"
        "                window.hover.update(cursor_main, frame=frame, window_pos=self._hover_window_position)\n"
        "            elif _browser_tooltip_position and self._hover_window_position is not None:\n"
        "                window.hover.update(cursor_main, window_pos=self._hover_window_position)\n"
        "            else:\n"
        "                window.hover.update(cursor_main)\n"
        "        window.schedule_redraw()\n"
        "        if browser.connection:\n"
        "            browser.model_times.append([_browser_model_frame, was_hovering, (thread_time_ns()-started)/1e6])"
    ),
)
compile(source, str(path), "exec")
path.write_text(source)


root = Path("/usr/lib/docking/python/docking")
for name, method in (
    ("platform/backends/base.py", "        return None"),
    (
        "platform/backends/x11/services/surface.py",
        "        return self._workarea.workarea_for(monitor, cached_only=True)",
    ),
):
    path = root / name
    source = path.read_text()
    replace(
        "    def set_external_workarea_changed_handler(",
        "    def cached_external_workarea(self, monitor):\n" + method + "\n\n"
        "    def set_external_workarea_changed_handler(",
    )
    compile(source, str(path), "exec")
    path.write_text(source)

path = root / "platform/backends/x11/impl/workarea.py"
source = path.read_text()
replace(
    "def workarea_for(self, monitor: MonitorSnapshot)",
    "def workarea_for(self, monitor: MonitorSnapshot, *, cached_only=False)",
)
replace("        key = monitor.connector or monitor.index\n", "")
replace(
    "        external = compute_external_workarea(\n",
    """        key = monitor.connector or monitor.index
        if cached_only and key not in self._native_workareas:
            return None
        external = compute_external_workarea(
""",
)
compile(source, str(path), "exec")
path.write_text(source)

path = root / "ui/display.py"
source = path.read_text()
source = source[: source.index("def popup_workarea(")] + (
    "from dataclasses import replace\n"
    "from time import monotonic_ns\n"
    "\n"
    "_browser_popup_area = True\n"
    "\n"
    "\n"
    "def popup_workarea(\n"
    "    popup: Gtk.Window,\n"
    "    anchor_x: float,\n"
    "    anchor_y: float,\n"
    "    *,\n"
    "    surface_service: SurfaceService | None = None,\n"
    ") -> Rect:\n"
    '    """Logical bounds of the anchor monitor, excluding external panels when known.\n'
    "\n"
    "    Select from the icon, not the proposed popup origin: an overflowing popup\n"
    "    can start on another monitor. Do not infer panel geometry on Wayland; use\n"
    "    GDK's workarea when the surface backend cannot distinguish reservations.\n"
    "    An explicit surface uses monitor_workarea(), including the dock's own\n"
    "    reservation when fitting an independent palette into the usable desktop.\n"
    "    Otherwise, use the transient parent's external_workarea().\n"
    '    """\n'
    "    started = monotonic_ns()\n"
    "    browser = getattr(getattr(popup.get_transient_for(), 'renderer', None), '_browser_paint', None)\n"
    "    display = popup.get_display()\n"
    "    monitor = display.get_monitor_at_point(int(anchor_x), int(anchor_y))\n"
    "    if monitor is None:\n"
    "        screen = popup.get_screen()\n"
    "        return Rect(0, 0, screen.get_width(), screen.get_height())\n"
    "    geometry = monitor.get_geometry()\n"
    "    bounds = Rect(geometry.x, geometry.y, geometry.width, geometry.height)\n"
    "    surface = surface_service\n"
    "    if surface is None:\n"
    "        parent = popup.get_transient_for()\n"
    "        surface = window_surface_service(parent) if parent is not None else None\n"
    "    snapshot = None\n"
    "    area = None\n"
    "    if surface is not None:\n"
    "        index = next(\n"
    "            (\n"
    "                i\n"
    "                for i in range(display.get_n_monitors())\n"
    "                if display.get_monitor(i) == monitor\n"
    "            ),\n"
    "            0,\n"
    "        )\n"
    "        snapshot = MonitorSnapshot(\n"
    "            index=index,\n"
    "            geometry=bounds,\n"
    "            scale=monitor.get_scale_factor(),\n"
    "            primary=monitor == display.get_primary_monitor(),\n"
    "            connector=monitor_connector(display, index),\n"
    "        )\n"
    "        if surface_service is None and _browser_popup_area:\n"
    "            area = surface.cached_external_workarea(snapshot)\n"
    "    cache_hit = area is not None\n"
    "    if area is None:\n"
    "        workarea = monitor.get_workarea()\n"
    "        area = Rect(workarea.x, workarea.y, workarea.width, workarea.height)\n"
    "        if surface is not None and snapshot is not None:\n"
    "            snapshot = replace(snapshot, workarea=area)\n"
    "            resolved = (\n"
    "                surface.monitor_workarea(snapshot)\n"
    "                if surface_service is not None\n"
    "                else surface.external_workarea(snapshot)\n"
    "            )\n"
    "            if resolved is not None:\n"
    "                area = resolved\n"
    "    if browser and browser.connection:\n"
    "        browser.popup_times.append([_browser_popup_area, cache_hit, (monotonic_ns()-started)/1e6])\n"
    "    left, top = max(bounds.x, area.x), max(bounds.y, area.y)\n"
    "    right, bottom = min(bounds.right, area.right), min(bounds.bottom, area.bottom)\n"
    "    if right <= left or bottom <= top:\n"
    "        return bounds\n"
    "    return Rect(left, top, right - left, bottom - top)\n"
)
compile(source, str(path), "exec")
path.write_text(source)


path = Path(
    "/usr/lib/docking/python/docking/platform/tray/implementations/unix/status_notifier.py"
)
source = path.read_text()
source = source.replace(
    "def legacy_tray_owner_name()", "def _original_tray_owner_name()", 1
)
source += (
    "from functools import cache\n"
    "from time import monotonic_ns, thread_time_ns\n"
    "\n"
    "from docking.platform.libraries import load_library\n"
    "\n"
    "_browser_tray_xlib = True\n"
    "_browser_tray_times = []\n"
    "\n"
    "\n"
    "@cache\n"
    "def _legacy_tray_xlib() -> ctypes.CDLL | None:\n"
    '    """Bind the X11 functions once for repeated tray polls."""\n'
    "    try:\n"
    '        lib = load_library("X11", "libX11.so.6")\n'
    "        lib.XOpenDisplay.argtypes = [ctypes.c_char_p]\n"
    "        lib.XOpenDisplay.restype = ctypes.c_void_p\n"
    "        lib.XDefaultScreen.argtypes = [ctypes.c_void_p]\n"
    "        lib.XDefaultScreen.restype = ctypes.c_int\n"
    "        lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]\n"
    "        lib.XInternAtom.restype = ctypes.c_ulong\n"
    "        lib.XGetSelectionOwner.argtypes = [ctypes.c_void_p, ctypes.c_ulong]\n"
    "        lib.XGetSelectionOwner.restype = ctypes.c_ulong\n"
    "        lib.XFetchName.argtypes = [\n"
    "            ctypes.c_void_p,\n"
    "            ctypes.c_ulong,\n"
    "            ctypes.POINTER(ctypes.c_char_p),\n"
    "        ]\n"
    "        lib.XFetchName.restype = ctypes.c_int\n"
    "        lib.XFree.argtypes = [ctypes.c_void_p]\n"
    "        lib.XCloseDisplay.argtypes = [ctypes.c_void_p]\n"
    "    except (AttributeError, OSError):\n"
    "        return None\n"
    "    return lib\n"
    "\n"
    "\n"
    "def _cached_tray_owner_name() -> str:\n"
    '    """Return the XEmbed system tray selection owner name on X11, if any."""\n'
    "    lib = _legacy_tray_xlib()\n"
    "    if lib is None:\n"
    '        return ""\n'
    "\n"
    "    display = lib.XOpenDisplay(None)\n"
    "    if not display:\n"
    '        return ""\n'
    "\n"
    "    try:\n"
    "        screen = lib.XDefaultScreen(display)\n"
    "        selection = lib.XInternAtom(\n"
    "            display,\n"
    '            f"_NET_SYSTEM_TRAY_S{screen}".encode(),\n'
    "            True,\n"
    "        )\n"
    "        if not selection:\n"
    '            return ""\n'
    "        owner = lib.XGetSelectionOwner(display, selection)\n"
    "        if not owner:\n"
    '            return ""\n'
    "        name = ctypes.c_char_p()\n"
    "        if lib.XFetchName(display, owner, ctypes.byref(name)) and name.value:\n"
    '            value = name.value.decode(errors="replace")\n'
    "            lib.XFree(name)\n"
    "            return value\n"
    '        return f"0x{owner:x}"\n'
    "    finally:\n"
    "        lib.XCloseDisplay(display)\n"
    "\n"
    "\n"
    "def legacy_tray_owner_name():\n"
    "    reuse = _browser_tray_xlib\n"
    "    began = monotonic_ns()\n"
    "    cpu = thread_time_ns()\n"
    "    try:\n"
    "        if reuse:\n"
    "            return _cached_tray_owner_name()\n"
    "        return _original_tray_owner_name()\n"
    "    finally:\n"
    "        _browser_tray_times.append([reuse, (monotonic_ns()-began)/1e6, (thread_time_ns()-cpu)/1e6])\n"
)
compile(source, str(path), "exec")
path.write_text(source)


path = Path("/usr/lib/docking/python/docking/ui/geometry.py")
source = path.read_text()
start = source.index("        inputs = capture_geometry_inputs(")
end = source.index("        key = None\n", start)
source = (
    source[:start]
    + (
        '        browser = getattr(getattr(self._window, "renderer", None), "_browser_paint", None)\n'
        "        prepared = getattr(browser, 'geometry_grid_inputs', None)\n"
        "        if prepared is None:\n"
        "            inputs = capture_geometry_inputs(\n"
        "                self._window, main_cursor=main_cursor, cursor_x=cursor_x,\n"
        "                cursor_y=cursor_y, drop_insert_index=drop_insert_index,\n"
        "            )\n"
        "        else:\n"
        "            from dataclasses import replace\n"
        "            inputs = replace(prepared, cursor_main=float(cursor_x), zoom_progress=1)\n"
    )
    + source[end:]
)
replace(
    """            browser.geometry_eligible += 1
            frame = browser.geometry_frames.get(key)""",
    (
        "            browser.geometry_eligible += 1\n"
        "            if getattr(browser, 'use_geometry_grid', False) and scope == browser.geometry_grid_scope:\n"
        "                frame = browser.geometry_grid.get(key)\n"
        "                if frame is not None:\n"
        "                    browser.geometry_grid_hits += 1\n"
        "                    return frame\n"
        "            frame = browser.geometry_frames.get(key)"
    ),
)
compile(source, str(path), "exec")
path.write_text(source)


path = Path("/usr/lib/docking/python/docking/ui/renderer.py")
source = path.read_text()
replace(
    "        for desktop_id, new_x in new_positions.items():\n            old_x = self.prev_positions.get(desktop_id)\n",
    (
        "        hover_only = (\n"
        "            self._browser_paint.suppress_hover_slide and self._browser_paint.direct_active\n"
        "            and tuple(new_positions) == tuple(self.prev_positions)\n"
        "        )\n"
        "        for desktop_id, new_x in (() if hover_only else new_positions.items()):\n"
        "            old_x = self.prev_positions.get(desktop_id)\n"
    ),
)
compile(source, str(path), "exec")
path.write_text(source)


def function_source(source, name):
    for statement in ast.parse(source).body:
        if isinstance(statement, ast.FunctionDef) and statement.name == name:
            return ast.get_source_segment(source, statement)
    raise ValueError(f"Missing guest popup function {name}")


popup_source_path = Path("/tmp/docking-popup-sources.json")
popup_sources = json.loads(popup_source_path.read_text())
popup_source_path.unlink()
for module, function in (
    ("applets/popup.py", "show_wrapped_popup"),
    ("applets/calendar/applet.py", "show_calendar_popup"),
):
    path = root / module
    source = path.read_text()
    replace(
        function_source(source, function),
        function_source(popup_sources[module], function),
    )
    if (
        module == "applets/calendar/applet.py"
        and "from datetime import date\n" not in source
    ):
        replace(
            "from collections.abc import Callable\n",
            "from collections.abc import Callable\nfrom datetime import date\n",
        )
    compile(source, str(path), "exec")
    path.write_text(source)
