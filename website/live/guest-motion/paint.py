"""Send native dock frames and accept coalesced hover in the website guest."""

import base64
import itertools
import json
import socket
import struct
import sys
from collections import OrderedDict
from io import BytesIO
from time import monotonic_ns

import cairo
import gi

gi.require_version("GdkX11", "3.0")
from docking.ui.browser_paint_coverage import Coverage
from gi.repository import GdkX11, GLib


class BrowserPaint:
    def __init__(self):
        self.listener = socket.socket(socket.AF_VSOCK, socket.SOCK_STREAM)
        self.listener.bind((socket.VMADDR_CID_ANY, 5913))
        self.listener.listen(1)
        self.listener.setblocking(False)
        self.connection = None
        self.pending = b""
        self.transmitting = False
        self.icon_numbers = itertools.count()
        self.images = {}
        self.effects = OrderedDict()
        self.sent_images = set()
        self.widget = None
        self.direct_handler = None
        self.direct_packets = 0
        self.direct_moves = 0
        self.native_moves = 0
        self.native_skipped = 0
        self.coverage = None
        self.cover_dirty = False
        self.direct_active = False
        self.direct_bytes = b""
        self.pending_hover = None
        self.blank = False
        self.cache_geometry = False
        self.geometry_scope = None
        self.geometry_frames = {}
        self.geometry_grid = {}
        self.geometry_grid_scope = None
        self.geometry_grid_inputs = None
        self.geometry_grid_hits = 0
        self.grid_started = False
        self.use_geometry_grid = False
        self.geometry_eligible = 0
        self.geometry_hits = 0
        self.suppress_hover_slide = False
        self.use_icon_ops = False
        self.icon_ops = None
        self.model_times = []
        self.popup_times = []
        self.default_switch_interval = sys.getswitchinterval()
        GLib.io_add_watch(
            self.listener.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN, self.accept
        )

    def accept(self, *_):
        connection, _ = self.listener.accept()
        if self.connection:
            connection.close()
            return True
        connection.setblocking(False)
        self.connection = connection
        sys.setswitchinterval(0.001)
        self.sent_images.clear()
        GLib.io_add_watch(
            connection.fileno(),
            GLib.PRIORITY_DEFAULT,
            GLib.IO_IN | GLib.IO_ERR | GLib.IO_HUP,
            self.on_input,
        )
        if self.widget:
            self.widget.queue_draw()
        return True

    def on_input(self, _source, condition):
        if self.connection is None:
            return False
        if condition & (GLib.IO_ERR | GLib.IO_HUP):
            self.disconnect()
            return False
        try:
            data = self.connection.recv(4096)
        except BlockingIOError:
            return True
        except OSError:
            self.disconnect()
            return False
        if not data:
            self.disconnect()
            return False
        raw = self.direct_bytes + data
        available = len(raw) - len(raw) % 4
        self.direct_bytes = raw[available:]
        if available:
            self.direct_packets += available // 4
            point = None
            for x, y in struct.iter_unpack("!HH", raw[:available]):
                if x == 65534 and y in (0, 1):
                    self.cache_geometry = bool(y)
                elif x == 65533 and y in (0, 1):
                    self.use_icon_ops = bool(y)
                elif x == 65521 and y in (0, 1):
                    self.suppress_hover_slide = bool(y)
                elif x == 65523 and y in (0, 1):
                    self.use_geometry_grid = bool(y)
                elif x == 65524 and y in (0, 1):
                    from docking.platform.tray.implementations.unix import (
                        status_notifier,
                    )

                    status_notifier._browser_tray_xlib = bool(y)
                elif x == 65526 and y in (0, 1):
                    from docking.ui import display

                    display._browser_popup_area = bool(y)
                elif x == 65527 and y in (0, 1):
                    from docking.ui import input_controller

                    input_controller._browser_model_frame = bool(y)
                elif x == 65528 and y in (0, 1):
                    from docking.ui import input_controller

                    input_controller._browser_tooltip_position = bool(y)
                elif x == 65530 and y in (0, 1):
                    from docking.ui import input_controller

                    input_controller._browser_reservation_fix = bool(y)
                elif x == 65531 and y in (0, 1):
                    from docking.ui import preview

                    preview._browser_preview_fix = bool(y)
                else:
                    point = x, y
            if point is None:
                return True
            x, y = point
            self.direct_active = self.can_route(x, y)
            if self.direct_active:
                needs_draw = self.pending_hover is None
                self.pending_hover = x, y
                if needs_draw and self.widget:
                    self.widget.queue_draw()
            else:
                self.pending_hover = None
        return True

    def can_route(self, x, y):
        if not (
            0 <= x < 960 and 0 <= y < 540 and self.blank and self.coverage is not None
        ):
            return False
        return not any(
            left <= x < left + width and top <= y < top + height
            for left, top, width, height in self.coverage.rects
        )

    def consume_hover(self):
        if self.pending_hover is None:
            return
        point = self.pending_hover
        self.pending_hover = None
        self.direct_active = bool(
            self.can_route(*point)
            and self.direct_handler
            and self.direct_handler(*point)
        )
        self.direct_moves += self.direct_active

    def disconnect(self):
        if self.coverage:
            self.coverage.close()
            self.coverage = None
        if self.connection:
            self.connection.close()
            sys.setswitchinterval(self.default_switch_interval)
        self.connection = None
        self.pending = b""
        self.transmitting = False
        self.cover_dirty = False
        self.sent_images.clear()
        self.direct_active = False
        self.direct_bytes = b""
        self.pending_hover = None
        self.blank = False
        if self.widget:
            self.widget.queue_draw()

    def pack(self, message):
        body = json.dumps(message, separators=(",", ":")).encode()
        return struct.pack("!I", len(body)) + body

    def coverage_changed(self):
        if self.coverage is not None:
            self.cover_dirty = True
            self.transmit()

    def transmit(self):
        if self.flush() and not self.transmitting:
            self.transmitting = True
            GLib.io_add_watch(
                self.connection.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_OUT, self.flush
            )

    def flush(self, *_):
        if self.connection and not self.pending and self.cover_dirty:
            self.pending = self.pack({"cover": self.coverage.rects})
            self.cover_dirty = False
        if not self.connection or not self.pending:
            self.transmitting = False
            return False
        try:
            sent = self.connection.send(self.pending)
        except BlockingIOError:
            return True
        except OSError:
            self.disconnect()
            return False
        self.pending = self.pending[sent:]
        if not self.pending and not self.cover_dirty:
            self.transmitting = False
            return False
        return True

    def add_image_ref(self, surface):
        if surface is None or surface.get_mime_data(cairo.MIME_TYPE_URI):
            return
        key = f"docking-image:{next(self.icon_numbers)}"
        encoded = BytesIO()
        surface.write_to_png(encoded)
        self.images[key] = base64.b64encode(encoded.getbuffer()).decode("ascii")
        surface.set_mime_data(cairo.MIME_TYPE_URI, key.encode("ascii"))

    def effect_surface(self, source, lighten):
        key = source, lighten
        icon = self.effects.get(key)
        if icon is not None:
            self.effects.move_to_end(key)
            return icon
        icon = cairo.ImageSurface(
            cairo.FORMAT_ARGB32, source.get_width(), source.get_height()
        )
        context = cairo.Context(icon)
        context.set_source_surface(source, 0, 0)
        context.paint()
        if lighten > 0:
            context.set_operator(cairo.OPERATOR_ADD)
            context.paint_with_alpha(lighten)
        self.add_image_ref(icon)
        self.effects[key] = icon
        if len(self.effects) > 96:
            self.effects.popitem(last=False)
        return icon

    def add_icon_op(self, renderer, image, x, y, size, angle):
        if self.icon_ops is None:
            return False
        self.add_image_ref(image)
        key = image.get_mime_data(cairo.MIME_TYPE_URI).decode("ascii")
        width, height = image.get_width(), image.get_height()
        scale_x, scale_y = size / width, size / height
        if angle:
            matrix = cairo.Matrix(x0=x, y0=y)
            renderer._rotate_icon(cr=matrix, size=size, angle=angle)
            matrix.scale(scale_x, scale_y)
            transform = tuple(matrix)
        else:
            transform = (scale_x, 0, 0, scale_y, x, y)
        self.icon_ops.append((key, width, height, *transform))
        return True

    def warm_geometry_grid(self, widget):
        from pathlib import Path

        from docking.ui.geometry import capture_geometry_inputs

        window = widget.get_toplevel()
        self.geometry_grid_inputs = capture_geometry_inputs(
            window,
            main_cursor=None,
            cursor_x=None,
            cursor_y=None,
            drop_insert_index=-1,
        )
        prepared = self.geometry_grid_inputs
        old_cache = self.cache_geometry
        self.cache_geometry = True
        started = monotonic_ns()
        try:
            for x in range(960):
                window.geometry.build_frame(cursor_x=float(x), cursor_y=0.0)
            self.geometry_grid_scope = self.geometry_scope
            self.geometry_grid = self.geometry_frames
            self.cache_geometry = False
            for x in (0.0, 125.0, 320.0, 480.0, 959.0):
                assert self.geometry_grid[x] == window.geometry.build_frame(
                    cursor_x=x, cursor_y=0.0
                )
        finally:
            self.geometry_frames = {}
            self.geometry_grid_inputs = None
            self.cache_geometry = old_cache
            self.geometry_eligible = 0
            self.geometry_hits = 0
        self.export_poses(prepared)
        elapsed = (monotonic_ns() - started) / 1e6
        assert len(self.geometry_grid) == 960, len(self.geometry_grid)
        Path("/tmp/docking-geometry-grid.stats").write_text(
            f"{len(self.geometry_grid)} poses in {elapsed:.0f} ms\n"
        )
        return False

    def export_poses(self, inputs):
        from array import array
        from pathlib import Path

        from docking.ui.geometry import dock_edge_padding, map_icon_position

        padding = dock_edge_padding(theme=inputs.theme)
        values = array("f")
        for frame in self.geometry_grid.values():
            values.extend((frame.shelf_main_pos, frame.shelf_main_extent))
            values.extend(frame.cursor_rect)
            for item in frame.item_geometries:
                x, y = map_icon_position(
                    pos=inputs.config.pos,
                    main_pos=item.main_pos,
                    cross_size=frame.cross_size,
                    edge_padding=padding,
                    scaled_size=item.scaled_size,
                    edge_origin=frame.content_cross_origin,
                )
                values.extend((x, y, item.scaled_size))
        self.pose_inputs = inputs
        Path("/tmp/docking-poses.f32").write_bytes(values.tobytes())

    def match_pose(self, config, theme, state, frame, renderer, icons):
        if (
            not icons
            or not self.geometry_grid
            or self.geometry_scope != self.geometry_grid_scope
        ):
            return None
        inputs = self.pose_inputs
        if config is not inputs.config or theme != inputs.theme or state.hide_offset:
            return None
        if (
            not config.zoom_enabled
            or config.dock_alignment != 0.5
            or config.pos != inputs.config.pos
        ):
            return None
        x = state.cursor_main
        expected = self.geometry_grid.get(x)
        if (
            expected is None
            or frame != expected
            or len(icons) != len(expected.item_geometries)
        ):
            return None
        if renderer.slide_offsets:
            return None
        if any(
            op[4] or op[5] or abs(op[3] * op[1] - item.scaled_size) > 0.001
            for op, item in zip(icons, expected.item_geometries, strict=True)
        ):
            return None
        return int(x)

    def publish(self, renderer, window_cr, widget, frame, config, theme, state):
        self.widget = widget
        if not self.grid_started and self.connection is None:
            self.grid_started = True
            GLib.timeout_add(2200, self.warm_geometry_grid, widget)
        if not self.connection:
            return False
        if self.pending:
            return self.blank
        alloc = widget.get_allocation()
        width, height = alloc.width, alloc.height
        if config.pos.value != "bottom" or width != 960:
            self.disconnect()
            return False
        if self.coverage is None:
            window = widget.get_toplevel().get_window()
            root = window.get_screen().get_root_window()
            self.coverage = Coverage(
                GdkX11.X11Window.get_xid(root),
                GdkX11.X11Window.get_xid(window),
                self.coverage_changed,
            )
        encoded = BytesIO()
        surface = cairo.SVGSurface(encoded, width, height)
        surface.set_document_unit(cairo.SVGUnit.PX)
        cr = cairo.Context(surface)
        self.icon_ops = (
            []
            if (
                self.use_icon_ops
                and state.drag_index < 0
                and state.drop_insert_index < 0
                and not state.drop_target_id
                and state.hide_offset < 1
            )
            else None
        )
        try:
            renderer._draw_content(
                cr=cr, frame=frame, config=config, theme=theme, state=state
            )
            icons = self.icon_ops
        finally:
            self.icon_ops = None
        del cr
        surface.finish()
        pose_x = self.match_pose(config, theme, state, frame, renderer, icons)
        svg = encoded.getvalue().decode("utf-8")
        images = {
            key: self.images[key] for key in self.images.keys() - self.sent_images
        }
        self.pending = self.pack(
            {
                "svg": svg,
                "icons": icons,
                "images": images,
                "width": width,
                "height": height,
                "cover": self.coverage.rects,
                "poseX": pose_x,
                "shelfWidth": renderer.smooth_shelf_w if pose_x is not None else None,
            }
        )
        from docking.platform.tray.implementations.unix import status_notifier

        status_notifier._browser_tray_times.clear()
        self.model_times = []
        self.popup_times = []
        self.sent_images.update(images)
        self.transmit()
        if self.connection and not self.blank:
            window_cr.set_operator(cairo.OPERATOR_CLEAR)
            window_cr.paint()
            self.blank = True
        return bool(self.connection)
