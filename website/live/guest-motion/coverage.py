"""Track X11 windows covering the live shelf."""

import struct
from ctypes import CDLL, POINTER, byref, c_char_p, c_int, c_uint32, c_void_p, string_at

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


class Coverage:
    def __init__(self, root, dock, on_change):
        self.root = root
        self.dock = dock
        self.on_change = on_change
        self.rects = []
        self.pointer_probe = None
        self.connection = connect(None, None)
        if connection_error(self.connection):
            disconnect(self.connection)
            raise RuntimeError("Could not observe the guest window stack")
        mask = c_uint32(1 << 19)
        change_mask(self.connection, root, 1 << 11, byref(mask))
        flush(self.connection)
        self.watcher = GLib.io_add_watch(
            get_fd(self.connection), GLib.PRIORITY_DEFAULT, GLib.IO_IN, self.on_events
        )
        self.refresh()

    def close(self):
        self.cancel_pointer()
        GLib.source_remove(self.watcher)
        disconnect(self.connection)

    def on_events(self, *_):
        dirty = False
        while event := poll_event(self.connection):
            kind = string_at(event, 1)[0] & 0x7F
            dirty |= 16 <= kind <= 26
            libc.free(event)
        self.receive_pointer()
        if dirty:
            self.refresh()
            # A synchronous coverage read can queue the pointer reply inside XCB.
            self.receive_pointer()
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
        reply = query_tree_reply(
            self.connection, query_tree(self.connection, handle), None
        )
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
        rects = []
        if dock in children:
            if dock != self.dock:
                dock_geometry = query_geometry(connection, dock)
            requests = [
                (query_attrs(connection, xid), query_geometry(connection, xid))
                for xid in children[children.index(dock) + 1 :]
            ]
            flush(connection)
            geometry = read_reply(connection, query_geometry_reply, dock_geometry, 24)
            if geometry:
                dx, dy, dw, dh, _ = struct.unpack_from("=hhHHH", geometry, 12)
                for attrs, rect in requests:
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
                    w += 2 * border
                    h += 2 * border
                    if x < dx + dw and dx < x + w and y < dy + dh and dy < y + h:
                        rects.append((x, y, w, h))
            else:
                for attrs, rect in requests:
                    discard_reply(connection, attrs)
                    discard_reply(connection, rect)
        if rects != self.rects:
            self.rects = rects
            self.on_change()
