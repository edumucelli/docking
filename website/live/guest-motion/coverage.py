"""Track X11 windows covering the live shelf."""

import struct
from ctypes import (
    CDLL, POINTER, byref, c_char_p, c_int, c_uint8, c_uint16, c_uint32, c_void_p, string_at,
)

from gi.repository import GLib

xcb = CDLL("libxcb.so.1")
libc = CDLL(None)
libc.free.argtypes = [c_void_p]


def function(name, result, *args):
    call = getattr(xcb, "xcb_" + name)
    call.restype = result
    call.argtypes = args
    return call


connect = function("connect", c_void_p, c_char_p, POINTER(c_int))
connection_error = function("connection_has_error", c_int, c_void_p)
disconnect = function("disconnect", None, c_void_p)
get_fd = function("get_file_descriptor", c_int, c_void_p)
query_tree = function("query_tree", c_uint32, c_void_p, c_uint32)
query_tree_reply = function("query_tree_reply", c_void_p, c_void_p, c_uint32, c_void_p)
children_of = function("query_tree_children", POINTER(c_uint32), c_void_p)
query_geometry = function("get_geometry", c_uint32, c_void_p, c_uint32)
query_geometry_reply = function(
    "get_geometry_reply", c_void_p, c_void_p, c_uint32, c_void_p
)
query_attrs = function("get_window_attributes", c_uint32, c_void_p, c_uint32)
query_attrs_reply = function(
    "get_window_attributes_reply", c_void_p, c_void_p, c_uint32, c_void_p
)
marker_name = b"_DOCKING_BROWSER_SHELF"
intern_atom = function("intern_atom", c_uint32, c_void_p, c_uint8, c_uint16, c_char_p)
intern_atom_reply = function("intern_atom_reply", c_void_p, c_void_p, c_uint32, c_void_p)
change_property = function(
    "change_property", None, c_void_p, c_uint8, c_uint32, c_uint32, c_uint32,
    c_uint8, c_uint32, c_void_p,
)
delete_property = function("delete_property", None, c_void_p, c_uint32, c_uint32)
change_mask = function(
    "change_window_attributes", c_uint32, c_void_p, c_uint32, c_uint32, c_void_p
)
poll_event = function("poll_for_event", c_void_p, c_void_p)
flush = function("flush", c_int, c_void_p)
query_pointer = function("query_pointer", c_uint32, c_void_p, c_uint32)
poll_reply = function(
    "poll_for_reply", c_int, c_void_p, c_uint32, POINTER(c_void_p), c_void_p
)
discard_reply = function("discard_reply", None, c_void_p, c_uint32)


def read_reply(connection, read, cookie, size):
    reply = read(connection, cookie, None)
    if reply is None:
        return None
    try:
        return string_at(reply, size)
    finally:
        libc.free(reply)


def sequence_is_older(sequence, reference):
    return (sequence - reference) & 0xFFFFFFFF >= 0x80000000


class Coverage:
    def __init__(self, root, dock, on_change):
        self.root = root
        self.dock = dock
        self.on_change = on_change
        self.rects = []
        self.dock_frame = 0
        self.marker_atom = self.marked_frame = 0
        self.dock_geometry = None
        self.lower_siblings = {}
        self.window_geometry = {}
        self.root_sequence = 0
        self.pointer_probe = None
        self.deferred = self.stale = self.frame_coverage = False
        self.refresh_id = 0
        self.connection = connect(None, None)
        if connection_error(self.connection):
            disconnect(self.connection)
            raise RuntimeError("Could not observe the guest window stack")
        mask = c_uint32(1 << 19)
        change_mask(self.connection, root, 1 << 11, byref(mask))
        marker = intern_atom(self.connection, 0, len(marker_name), marker_name)
        flush(self.connection)
        self.watcher = GLib.io_add_watch(
            get_fd(self.connection), GLib.PRIORITY_DEFAULT, GLib.IO_IN, self.on_events
        )
        self.refresh()
        reply = read_reply(self.connection, intern_atom_reply, marker, 12)
        if reply:
            self.marker_atom = struct.unpack_from("=I", reply, 8)[0]
            self.update_marker(self.dock_frame)

    def update_marker(self, frame):
        if not self.marker_atom or self.marked_frame == frame:
            return
        self.marked_frame = frame
        if frame:
            value = c_uint32(frame)
            # X11 WINDOW, 32-bit format, PropModeReplace.
            change_property(self.connection, 0, self.root, self.marker_atom, 33, 32, 1, byref(value))
        else:
            delete_property(self.connection, self.root, self.marker_atom)
        flush(self.connection)

    def close(self):
        self.cancel_pointer()
        GLib.source_remove(self.watcher)
        if self.refresh_id:
            GLib.source_remove(self.refresh_id)
        self.update_marker(0)
        disconnect(self.connection)

    def on_events(self, *_):
        dirty = False
        configures = []
        while event := poll_event(self.connection):
            kind = string_at(event, 1)[0]
            if kind == 22:
                if self.deferred:
                    dirty = True
                else:
                    configures.append(string_at(event, 36))
            else:
                dirty |= 16 <= (kind & 0x7F) <= 26
            libc.free(event)
        if self.deferred:
            self.stale |= dirty
            self.receive_pointer()
            return True
        if not self.frame_coverage:
            self.receive_pointer()
        if self.stale or dirty or (configures and not self.apply_configures(configures)):
            if self.frame_coverage:
                # The compositor clips the browser shelf while GTK paints the window.
                self.stale = True
                self.queue_refresh()
            else:
                self.refresh()
                # A synchronous read can queue the pointer reply inside XCB.
                self.receive_pointer()
        if self.frame_coverage:
            self.receive_pointer()
        return True

    def resume_after_drag(self):
        self.deferred = False
        if self.stale:
            self.queue_refresh()

    def queue_refresh(self):
        if not self.refresh_id:
            self.refresh_id = GLib.idle_add(self.refresh_if_stale)

    def refresh_if_stale(self):
        self.refresh_id = 0
        if self.stale and not self.deferred:
            self.refresh()
            self.receive_pointer()
        return GLib.SOURCE_REMOVE

    def apply_configures(self, packets):
        if self.dock_geometry is None:
            return False
        updated = {}
        for packet in packets:
            event, window, lower, x, y, w, h, border = struct.unpack_from(
                "=IIIhhHHH", packet, 4
            )
            sequence = struct.unpack_from("=I", packet, 32)[0]
            if sequence_is_older(sequence, self.root_sequence):
                continue
            if (
                event != self.root
                or window == self.dock_frame
                or self.lower_siblings.get(window) != lower
            ):
                return False
            previous = updated.get(window, self.window_geometry.get(window))
            if previous and not sequence_is_older(sequence, previous[0]):
                updated[window] = sequence, (x, y, w + 2 * border, h + 2 * border)
        self.window_geometry.update(updated)
        self.publish_rects()
        return True

    def request_pointer(self, callback):
        self.cancel_pointer()
        self.pointer_probe = query_pointer(self.connection, self.dock), callback
        flush(self.connection)

    def cancel_pointer(self):
        if self.pointer_probe:
            discard_reply(self.connection, self.pointer_probe[0])
            self.pointer_probe = None

    def receive_pointer(self):
        if not self.pointer_probe:
            return
        sequence, callback = self.pointer_probe
        reply = c_void_p()
        if not poll_reply(self.connection, sequence, byref(reply), None):
            return
        self.pointer_probe = None
        position = None
        if reply:
            packet = string_at(reply, 24)
            libc.free(reply)
            if packet[1]:  # same_screen
                position = struct.unpack_from("=hh", packet, 20)
        callback(position)

    def tree(self, handle):
        cookie = query_tree(self.connection, handle)
        reply = query_tree_reply(self.connection, cookie, None)
        if handle == self.root:
            self.root_sequence = cookie
        if reply is None:
            return 0, []
        try:
            info = string_at(reply, 32)
            return struct.unpack_from("=I", info, 12)[0], children_of(reply)[
                : struct.unpack_from("=H", info, 16)[0]
            ]
        finally:
            libc.free(reply)

    def refresh(self):
        connection = self.connection
        dock = self.dock
        dock_geometry = query_geometry(connection, dock)
        _, children = self.tree(self.root)
        while dock and dock not in children:
            dock, _ = self.tree(dock)
        if dock != self.dock:
            discard_reply(connection, dock_geometry)
        self.dock_frame = dock
        self.update_marker(dock)
        self.dock_geometry = None
        self.window_geometry = {}
        # X11 reports the sibling immediately below the moved window.
        self.lower_siblings = dict(zip(children, [0, *children]))
        if dock in children:
            if dock != self.dock:
                dock_geometry = query_geometry(connection, dock)
            requests = [
                (xid, query_attrs(connection, xid), query_geometry(connection, xid))
                for xid in children[children.index(dock) + 1 :]
            ]
            flush(connection)
            geometry = read_reply(connection, query_geometry_reply, dock_geometry, 24)
            if geometry:
                self.dock_geometry = struct.unpack_from("=hhHH", geometry, 12)
                for xid, attrs, rect in requests:
                    info = read_reply(connection, query_attrs_reply, attrs, 28)
                    geom = read_reply(connection, query_geometry_reply, rect, 24)
                    if (
                        not info
                        or not geom
                        or info[26] != 2
                        or struct.unpack_from("=H", info, 12)[0] != 1
                    ):
                        continue
                    x, y, w, h, border = struct.unpack_from("=hhHHH", geom, 12)
                    self.window_geometry[xid] = rect, (x, y, w + 2 * border, h + 2 * border)
            else:
                for _, attrs, rect in requests:
                    discard_reply(connection, attrs)
                    discard_reply(connection, rect)
        self.stale = False
        self.publish_rects()

    def publish_rects(self):
        rects = []
        if self.dock_geometry is not None:
            dx, dy, dw, dh = self.dock_geometry
            for _, (x, y, w, h) in self.window_geometry.values():
                if x < dx + dw and dx < x + w and y < dy + dh and dy < y + h:
                    rects.append((x, y, w, h))
        if rects != self.rects:
            self.rects = rects
            self.on_change()
