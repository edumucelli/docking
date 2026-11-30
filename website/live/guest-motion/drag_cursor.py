"""Present the native GTK drag image as an X11 cursor in the browser guest."""

import ctypes

import cairo
from gi.repository import Gdk, GdkPixbuf, GdkX11, Gtk

_shim = ctypes.PyDLL(None)
_shim.docking_use_drag_cursor.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong]
_shim.docking_use_drag_cursor.restype = ctypes.c_int
_shim.docking_clear_drag_cursor.argtypes = []
_shim.docking_clear_drag_cursor.restype = None
_shim.docking_copy_drag_pointer.argtypes = [
    ctypes.c_int,
    ctypes.c_ulong,
    ctypes.POINTER(ctypes.c_uint),
    ctypes.POINTER(ctypes.c_uint),
    ctypes.c_uint,
]
_shim.docking_copy_drag_pointer.restype = ctypes.c_int


def set_drag_cursor(widget, context, pixbuf, hotspot):
    device = context.get_device()
    source = context.get_source_window()
    if not isinstance(device, GdkX11.X11DeviceXI2) or not isinstance(source, GdkX11.X11Window):
        return None

    device_id = device.get_property("device-id")
    window = GdkX11.X11Window.get_xid(source)
    dimensions = (ctypes.c_uint * 4)()
    values = (ctypes.c_uint * 4096)()
    count = _shim.docking_copy_drag_pointer(device_id, window, dimensions, values, len(values))
    if not count:
        return None

    width, height, hot_x, hot_y = dimensions
    pixels = bytearray(ctypes.string_at(values, count * 4))
    pointer = cairo.ImageSurface.create_for_data(pixels, cairo.FORMAT_ARGB32, width, height, width * 4)
    x, y = max(hotspot, hot_x), max(hotspot, hot_y)
    width = x + max(width - hot_x, pixbuf.get_width() - hotspot)
    height = y + max(height - hot_y, pixbuf.get_height() - hotspot)
    combined = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    paint = cairo.Context(combined)
    Gdk.cairo_set_source_pixbuf(paint, pixbuf, x - hotspot, y - hotspot)
    paint.paint()
    paint.set_source_surface(pointer, x - hot_x, y - hot_y)
    paint.paint()

    cursor = Gdk.Cursor.new_from_surface(widget.get_display(), combined, x, y)
    if cursor is None or _shim.docking_use_drag_cursor(device_id, window, GdkX11.X11Cursor.get_xcursor(cursor)) != 0:
        return None

    transparent = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 1, 1)
    transparent.fill(0)
    Gtk.drag_set_icon_pixbuf(context, transparent, 0, 0)
    return cursor


def clear_drag_cursor():
    _shim.docking_clear_drag_cursor()
