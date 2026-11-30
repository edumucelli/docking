"""Show the desktop background and small native windows for demo launchers."""

import sys
from pathlib import Path

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk


def paint(widget, context):
    gradient = cairo.LinearGradient(0, 0, 0, widget.get_allocated_height())
    gradient.add_color_stop_rgb(0, 0.34, 0.56, 0.70)
    gradient.add_color_stop_rgb(1, 0.30, 0.60, 0.10)
    context.set_source(gradient)
    context.paint()


def main() -> None:
    if len(sys.argv) == 1:
        window = Gtk.Window(title="Docking demo desktop")
        window.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        window.set_decorated(False)
        window.set_accept_focus(False)
        geometry = window.get_display().get_monitor(0).get_geometry()
        window.set_default_size(geometry.width, geometry.height)
        window.move(geometry.x, geometry.y)
        area = Gtk.DrawingArea()
        area.connect("draw", paint)
        window.add(area)
    elif len(sys.argv) == 2:
        path = sys.argv[1]
        window = Gtk.Window(title=Path(path).name)
        image = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 800, 450, True)
        window.add(Gtk.Image.new_from_pixbuf(image))
    else:
        kind, name, desktop_id = sys.argv[1:]
        window = Gtk.Window(title=f"{name} (demo)")
        window.set_wmclass(desktop_id, desktop_id)
        window.set_default_size(620, 360)
        text = Gtk.TextView()
        text.set_top_margin(22)
        text.set_left_margin(22)
        text.get_buffer().set_text(
            f"{kind} demo window\n\n"
            "Use Docking to switch to this window, minimize it, or close it."
        )
        window.add(text)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
