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
    "        self._window = window\n        self._browser_button_down = False\n        window.renderer._browser_paint.direct_handler = self._direct_hover\n        window.tooltip._preview_context_click = (\n            lambda: self._browser_button_down and self._click_button == MOUSE_RIGHT\n        )\n",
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
            self._window.renderer._browser_paint.queue_shelf_draw(widget)""",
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
        browser = self._window.renderer._browser_paint
        browser.direct_active = False
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            browser.announce_press(self._window, _widget, event)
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
            "            warm = browser.geometry_grid_scope\n"
            "            if browser.blank and warm is not None and scope[:-1] == warm[:-1]:\n"
            "                if scope == warm or tuple(values[1:] for values in scope[-1]) == tuple(values[1:] for values in warm[-1]):\n"
            "                    frame = browser.geometry_grid.get(inputs.cursor_main)\n"
            "                    if frame is not None:\n"
            "                        return frame if scope == warm else _rebind_slot_geometry(frame, inputs.items)\n"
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
    result = with_geometry_cache(path.read_text()) + """


from dataclasses import replace as _replace_slot_frame


def _rebind_slot_geometry(frame, items):
    return _replace_slot_frame(
        frame,
        item_geometries=tuple(
            geometry if geometry.item is item else geometry._replace(item=item)
            for geometry, item in zip(frame.item_geometries, items, strict=True)
        ),
    )
"""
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
            if self._browser_paint.connection:
                self._browser_paint.add_image_ref(source_surface)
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
        if self._browser_paint.connection and darken <= 0:
            self._browser_paint.add_image_ref(icon_surface)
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


path = root / "ui/dock_window.py"
source = path.read_text()
replace(
    "        self.drawing_area.queue_draw()\n        return False",
    "        self.renderer._browser_paint.queue_shelf_draw(self.drawing_area)\n        return False",
)
compile(source, str(path), "exec")
path.write_text(source)


for module, draws in (
    ("hover.py", (("self._window.drawing_area", "self._window"),)),
    (
        "interaction.py",
        (("self._window.drawing_area", "self._window"), ("widget", "self._window")),
    ),
):
    path = root / "ui" / module
    source = path.read_text()
    for widget, window in draws:
        replace(
            f"        {widget}.queue_draw()",
            f"        {window}.renderer._browser_paint.queue_shelf_draw({widget})",
        )
    compile(source, str(path), "exec")
    path.write_text(source)


path = root / "ui/effects.py"
source = path.read_text()
replace(
    "        self._drawing_area.queue_draw()\n",
    (
        "        window = self._drawing_area.get_toplevel()\n"
        '        browser = getattr(getattr(window, "renderer", None), "_browser_paint", None)\n'
        "        if browser is None:\n"
        "            self._drawing_area.queue_draw()\n"
        "        else:\n"
        "            browser.queue_shelf_draw(self._drawing_area)\n"
    ),
)
compile(source, str(path), "exec")
path.write_text(source)


path = root / "ui/dnd.py"
source = path.read_text()
assert source.count("widget.queue_draw()") == 6
source = source.replace(
    "widget.queue_draw()", "self._renderer._browser_paint.queue_shelf_draw(widget)"
)
replace(
    """        # Track cursor during drag so the renderer can pin the dragged item's
        # running-indicator dot under the drag ghost instead of letting it drift
        # to the layout slot center as the model reorders.
        self._window.cursor_x = float(x)
        self._window.cursor_y = float(y)

""",
    "",
)
replace(
    "        if new_index != self.drag_index:\n",
    "        # Use the new cursor when the model listener prepares the shelf frame.\n"
    "        self._window.cursor_x = float(x)\n"
    "        self._window.cursor_y = float(y)\n"
    "        reordered = new_index != self.drag_index\n"
    "        if reordered:\n",
)
replace(
    """        self._renderer._browser_paint.queue_shelf_draw(widget)
        return True

    def _on_drag_drop(""",
    """        browser = self._renderer._browser_paint
        browser.drag_resting = frame
        browser.queue_shelf_draw(widget)
        if reordered:
            browser.refresh_drag(widget, self)
        return True

    def _on_drag_drop(""",
)
replace(
    "                self._dragged_item = item\n                if item.icon:",
    "                self._dragged_item = item\n"
    "                browser = self._renderer._browser_paint\n"
    "                browser.begin_drag_coverage()\n"
    "                browser.announce_drag(self.drag_index, frame, self._window.config, self._window.theme)\n"
    "                if browser.drag_resting is not None:\n"
    "                    browser.queue_shelf_draw(widget)\n"
    "                    browser.refresh_drag(widget, self)\n"
    "                if item.icon:",
)
replace(
    '        self._reconcile_autohide_after_drag(reason="drag-end")\n',
    '        self._reconcile_autohide_after_drag(reason="drag-end")\n'
    "        self._renderer._browser_paint.end_drag_coverage()\n"
    "        clear_drag_cursor()\n"
    "        self._browser_drag_cursor = None\n",
)
replace(
    "        self._drag_from = self.drag_index = -1\n        self._dragged_item = None",
    "        self._drag_from = self.drag_index = -1\n"
    "        self._browser_drag_cursor = None\n        self._dragged_item = None",
)
replace(
    """                        Gtk.drag_set_icon_pixbuf(
                            context, scaled, icon_size // 2, icon_size // 2
                        )""",
    """                        if self._renderer._browser_paint.blank:
                            self._browser_drag_cursor = set_drag_cursor(widget, context, scaled, icon_size // 2)
                        if self._browser_drag_cursor is None:
                            Gtk.drag_set_icon_pixbuf(
                                context, scaled, icon_size // 2, icon_size // 2
                            )""",
)
source += "\nfrom docking.ui.browser_drag_cursor import clear_drag_cursor, set_drag_cursor\n"
compile(source, str(path), "exec")
path.write_text(source)


path = root / "ui/stack.py"
source = path.read_text()
# The existing layout key includes the current content and icon size.
replace(
    """        on_closed = self._stack_closed
        if self._stack_owner_id is not None:
            self.invalidate_owner(self._stack_owner_id)
""",
    "        on_closed = self._stack_closed\n",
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


path = root / "ui/tooltip.py"
source = path.read_text()
replace(
    "        self._popup_visible: Callable[[], bool] = lambda: False\n",
    "        self._popup_visible: Callable[[], bool] = lambda: False\n"
    "        self._preview_context_click: Callable[[], bool] = lambda: False\n",
)
replace(
    """        def run() -> bool:
            self._pending_show_source = 0
""",
    """        def run() -> bool:
            self._pending_show_source = 0
            if self._preview_context_click():
                return False
""",
)
compile(source, str(path), "exec")
path.write_text(source)


for module, field in (("clock", "_calendar_popup"), ("calendar", "_popup")):
    path = root / "applets" / module / "applet.py"
    source = path.read_text()
    if module == "clock":
        replace(
            "        self._timer = _ClockTimer()\n",
            "        self._timer = _ClockTimer()\n        self._preview_tick_source = 0\n",
        )
        replace(
            "        self._timer.stop()\n",
            "        self._timer.stop()\n        self._cancel_preview_tick()\n",
        )
        replace(
            "        if check_alarm(now_ts=now_ts, alarm_target=self._alarm_target):\n",
            "        alarm_due = check_alarm(now_ts=now_ts, alarm_target=self._alarm_target)\n"
            "        if alarm_due:\n",
        )
        replace(
            "        if should_present:\n            self.present()\n",
            """        if alarm_due:
            self._cancel_preview_tick()
            self.present()
        elif should_present and not self._preview_tick_source:
            # Let already queued GTK paint work run before refreshing the clock face.
            self._preview_tick_source = GLib.idle_add(self._present_preview_tick)

    def _present_preview_tick(self):
        self._preview_tick_source = 0
        self.present()
        return GLib.SOURCE_REMOVE

    def _cancel_preview_tick(self):
        if self._preview_tick_source:
            GLib.source_remove(self._preview_tick_source)
            self._preview_tick_source = 0
""",
        )
        replace(
            "    def get_menu_items(self) -> list[Gtk.MenuItem]:\n",
            """    def _preview_menu_state(self):
        return (self._show_digital, self._show_military, self._show_date,
                self._show_seconds, self._alarm_target, self.item.is_urgent,
                self.icon_source())

    def get_menu_items(self) -> list[Gtk.MenuItem]:
""",
        )
    anchor = f"        if self.{field} and self.{field}.get_visible():"
    replace(
        anchor,
        "        from docking.ui.browser_calendar import toggle_retained_calendar\n\n"
        f"        if toggle_retained_calendar(self.{field}, self.popup_anchor):\n"
        "            return\n"
        + anchor,
    )
    compile(source, str(path), "exec")
    path.write_text(source)


path = root / "ui/menu.py"
source = path.read_text()
replace(
    "        menu.popup_at_pointer(event)\n\n    def _invalidate_folder_target_cache",
    """        if item is None:
            self._dock_window.renderer._browser_paint.let_menu_paint_first(menu)
        if _clock_menu_transfer is None or item is None or item.desktop_id != "applet://clock":
            menu.popup_at_pointer(event)
            return
        _clock_menu_transfer(1)
        try:
            menu.popup_at_pointer(event)
        finally:
            _clock_menu_transfer(0)

    def _invalidate_folder_target_cache""",
)
source += """

from ctypes import CDLL as _MenuLibrary, c_int as _MenuInt

_clock_menu_transfer = getattr(_MenuLibrary(None), "docking_clock_menu_transfer", None)
if _clock_menu_transfer is not None:
    _clock_menu_transfer.argtypes = [_MenuInt]
    _clock_menu_transfer.restype = None
"""
replace(
    "        self._context_menu: Gtk.Menu | None = None\n",
    "        self._context_menu: Gtk.Menu | None = None\n"
    "        self._preview_context_menus = {}\n",
)
replace(
    """        menu = self._context_menu_for(item)
        if item:
            self._build_item_menu(menu=menu, item=item)
        else:
            insert_idx = self._insert_index(cursor_main=cursor_main, frame=frame)
            self._build_dock_menu(menu=menu, insert_index=insert_idx)
""",
    """        insert_idx = self._insert_index(cursor_main=cursor_main, frame=frame) if item is None else None
        menu, build = self._preview_context_menu(item, insert_idx)
        if build:
            if item is None:
                self._build_dock_menu(menu=menu, insert_index=insert_idx)
            else:
                self._build_item_menu(menu=menu, item=item)
""",
)
replace(
    "    def _context_menu_for(self, item: DockItem | None) -> Gtk.Menu:\n",
    """    def _preview_context_menu(self, item, insert_idx):
        if item is None:
            kind = "dock"
            state = (insert_idx, tuple(entry.desktop_id for entry in self._model.pinned_items
                                      if is_applet(desktop_id=entry.desktop_id)))
        elif item.desktop_id == "applet://clock" and (clock := self._model.get_applet(item.desktop_id)):
            kind = "clock"
            state = (clock, self._config.lock_icons, clock._preview_menu_state())
        else:
            return self._context_menu_for(item), True

        entry = self._preview_context_menus.get(kind)
        if entry is not None:
            saved, menu = entry
            if menu in self._open_menus or menu.get_mapped():
                return self._context_menu_for(item), True
            if saved == state and menu.get_children():
                self._open_menus.add(menu)
                self._runtime.menu_popup_opened()
                return menu, False
            # The new state needs fresh actions and GTK rows.
            del self._preview_context_menus[kind]
            menu.destroy()

        menu = self._new_popup_menu()
        self._preview_context_menus[kind] = (state, menu)
        return menu, True

    def _context_menu_for(self, item: DockItem | None) -> Gtk.Menu:
""",
)
replace(
    """        if menu not in self._open_menus:
            if menu is self._context_menu:
""",
    """        if menu not in self._open_menus:
            for kind, (_, cached) in self._preview_context_menus.items():
                if menu is cached:
                    pending = getattr(menu, "_preview_applets_placeholder", None)
                    # Refresh the lazy catalog after a visitor opens it.
                    if kind == "clock" or (pending is not None and pending.get_parent() is not None):
                        return False
                    del self._preview_context_menus[kind]
                    break
            if menu is self._context_menu:
""",
)
replace(
    """        self._defer_applet_submenu(add_applet, self._populate_add_applet_menu)
        menu.append(add_applet)
""",
    """        self._defer_applet_submenu(add_applet, self._populate_add_applet_menu)
        menu._preview_applets_placeholder = add_applet.get_submenu().get_children()[0]
        menu.append(add_applet)
""",
)
compile(source, str(path), "exec")
path.write_text(source)
