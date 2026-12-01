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

"""Window preview popup for running applications hovered in the dock.

What a preview is supposed to do

The preview popup is not just a tooltip with thumbnails. It is the continuation
of the user's interaction with a running application icon.

Typical user flow:

    pointer hovers running app
       |
       +--> preview delay expires
       |
       +--> popup with window thumbnails appears
       |
       +--> user moves from dock to preview
       |
       +--> user activates a window from the preview

That flow has one major consequence:

    dock + preview behave like one temporary interaction region

If the dock hid the moment the pointer left the icon, the preview would become
unusable. This is why preview behavior is intentionally different from tooltip
behavior.

What this module owns

This module owns:

- preview popup creation and widget structure,
- delayed hide of the preview popup,
- preview enter/leave tracking,
- window activation from thumbnail clicks,
- releasing autohide only when the preview truly stops being relevant.

It does not own:

- hover detection,
- the decision to arm preview show,
- dock-wide effective hover state,
- autohide animation math.
- platform-specific preview capture.

Those belong to HoverManager and the interaction/autohide layers.

Why preview leave is not normal leave

The important policy is:

    preview visible => leaving the dock does not immediately mean hide

ASCII view:

    +-----------+        gap        +----------------------+
    |   dock    |  ------------->   | preview popup        |
    |   icon    |                   | [thumb] [thumb] ...  |
    +-----------+                   +----------------------+

The gap exists because the preview is a separate popup window. The pointer must
physically cross that space. If the dock hid instantly on dock leave, the user
would see a hide/show flicker or lose the target before reaching it.

So the practical policy is:

- leave dock while preview visible -> schedule preview hide, do not autohide yet
- enter preview -> keep interaction alive
- leave preview and do not return -> preview hides, then autohide may proceed

That policy is one of the key behavioral differences between preview and
tooltip.

Thumbnail capture model

Preview thumbnails try to show real window contents, but the way that happens
is platform-owned. The popup asks a PreviewService for an image using a
backend-neutral WindowId. On X11 that service can still do foreign-window
capture internally; on a future native Wayland backend it should return an
image only when compositor support exists. If capture is unavailable, this UI
falls back to the app icon resolved through WindowService.

Why CSS and widget structure live here

The preview popup is a fairly self-contained UI surface:

- popup window
- thumbnail widgets
- labels
- hover styling
- click behavior

Unlike the dock itself, it does not need to participate in the full draw/input
shape model. So it is reasonable for this module to own its CSS and widget tree
instead of pushing those concerns into the main renderer.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import lru_cache, partial
from typing import TYPE_CHECKING, cast

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from docking.core.config import DEFAULT_WINDOW_PREVIEW_THUMBNAIL_WIDTH
from docking.core.position import Position, is_horizontal
from docking.log import get_logger
from docking.platform.backends.base import Size, WindowId, WindowService, WindowSnapshot
from docking.ui.display import clamp_popup, popup_workarea
from docking.ui.display import scrolled_popup_size as preview_size

if TYPE_CHECKING:
    from docking.platform.application_icons import ApplicationIcons
    from docking.platform.backends.base import PreviewImage, PreviewService
    from docking.ui.autohide import AutoHideController
    from docking.ui.window_outline import WindowOutline

log = get_logger(name="preview")

THUMB_W = DEFAULT_WINDOW_PREVIEW_THUMBNAIL_WIDTH
THUMB_H = 150
POPUP_PADDING = 8
THUMB_SPACING = 8
LABEL_CHARS_DIVISOR = 8
LABEL_MIN_CHARS = 12
PREVIEW_HIDE_DELAY_MS = 300
PREVIEW_REFRESH_INTERVAL_MS = 100
ICON_FALLBACK_SIZE = 64
PREVIEW_GAP_PX = 40

_CSS = b"""
.preview-popup {
    background-color: rgba(30, 30, 30, 0.92);
    border-radius: 8px;
    border: 1px solid rgba(100, 100, 100, 0.6);
    padding: 8px;
}
.preview-image {
    border-radius: 4px;
    border: 2px solid transparent;
    padding: 0;
}
.preview-popup viewport {
    background-color: transparent;
}
.preview-thumb:hover .preview-image {
    border-color: rgba(100, 180, 255, 0.8);
    background-color: rgba(100, 180, 255, 0.15);
}
.preview-label {
    color: white;
    font-size: 11px;
    background-color: rgba(40, 40, 40, 0.55);
    border-radius: 3px;
    padding: 1px 4px;
    margin-top: 2px;
}
"""


def thumbnail_size(width: int) -> tuple[int, int]:
    """Return (width, height) for a thumbnail, keeping the 4:3 default ratio."""
    height = (2 * width * THUMB_H + THUMB_W) // (2 * THUMB_W)
    return width, height


def label_max_chars(width: int) -> int:
    """Title length that fits under a thumbnail of ``width`` pixels."""
    return max(LABEL_MIN_CHARS, width // LABEL_CHARS_DIVISOR)


def _install_css() -> None:
    """Install CSS for preview popup (once)."""
    provider = Gtk.CssProvider()
    provider.load_from_data(_CSS)
    screen = Gdk.Screen.get_default()
    if screen is not None:
        Gtk.StyleContext.add_provider_for_screen(
            screen,
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )


@lru_cache(maxsize=1)
def _ensure_css() -> None:
    _install_css()


class PreviewPopup(Gtk.Window):
    """Floating popup showing window thumbnails for a dock item."""

    def __init__(
        self, window_tracker: WindowService, preview_service: PreviewService
    ) -> None:
        super().__init__(type=Gtk.WindowType.POPUP)
        _ensure_css()

        self._tracker = window_tracker
        self._preview_service = preview_service
        self._autohide: AutoHideController | None = None
        self._pointer_inside_dock: Callable[[], bool] | None = None
        self._hide_timer_id: int = 0
        self._preview_refresh_timer_id: int = 0
        self._unsubscribe_preview: Callable[[], None] | None = None
        self._anchor: tuple[float, float, float, Position] | None = None
        self._relayout: Callable[[], None] | None = None
        self._thumbnail_images: dict[
            WindowId, tuple[Gtk.Image, int, int, PreviewImage | None]
        ] = {}
        self._current_desktop_id: str = ""
        self._application_icons: ApplicationIcons | None = None
        self._unsubscribe_icons: Callable[[], None] | None = None
        self._fallback_icons: dict[WindowId, GdkPixbuf.Pixbuf | None] = {}
        self._thumbnail_outline_enabled: Callable[[], bool] = lambda: False
        self._thumbnail_width: Callable[[], int] = lambda: THUMB_W
        self._outline: WindowOutline | None = None
        self._outline_enabled: Callable[[], bool] = lambda: False

        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.TOOLTIP)
        self.set_app_paintable(True)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)

        self.get_style_context().add_class("preview-popup")

        self.connect("enter-notify-event", self._on_enter)
        self.connect("leave-notify-event", self._on_leave)
        self.connect("hide", lambda _widget: self._stop_preview_updates())
        self.connect("destroy", self._on_destroy)

    def set_autohide(self, controller: AutoHideController | None) -> None:
        self._autohide = controller

    def set_application_icons(self, source: ApplicationIcons) -> None:
        self._stop_preview_updates()
        self._application_icons = source

    def set_thumbnail_outline_enabled(self, enabled: Callable[[], bool]) -> None:
        """Set the live probe for the hovered-thumbnail border (polled per hover)."""
        self._thumbnail_outline_enabled = enabled

    def set_thumbnail_width_probe(self, probe: Callable[[], int]) -> None:
        """Set the live thumbnail width probe (polled each time the popup is built)."""
        self._thumbnail_width = probe

    def set_window_outline(
        self, outline: WindowOutline | None, enabled: Callable[[], bool]
    ) -> None:
        """Attach the hover outline overlay; ``enabled`` is polled per hover."""
        self._outline = outline
        self._outline_enabled = enabled

    def set_pointer_inside_dock_probe(self, probe: Callable[[], bool]) -> None:
        self._pointer_inside_dock = probe

    def show_for_item(
        self,
        desktop_id: str,
        anchor_x: float,
        icon_w: float,
        anchor_y: float,
        position: Position,
    ) -> None:
        """Show preview popup near a dock icon.

        Anchor coordinates are in absolute screen-space (not window-local):
        - Horizontal docks: anchor_x = icon left edge, anchor_y = icon
          inner edge (top for bottom dock, bottom for top dock).
        - Vertical docks: anchor_x = icon inner edge, anchor_y = icon
          top edge along main axis.

        The popup is centered on the icon along the main axis and offset
        away from the screen edge along the cross axis.
        """
        windows = self._tracker.list_preview_windows(desktop_id)
        self._cancel_hide_timer()
        self._show_windows(desktop_id, windows, (anchor_x, icon_w, anchor_y, position))

    def reconcile_windows(self) -> None:
        """Keep an open preview in sync with eligible windows."""
        if not self.get_visible() or self._anchor is None:
            return
        windows = self._tracker.list_preview_windows(self._current_desktop_id)
        if {window.id for window in windows} != self._thumbnail_images.keys():
            self._show_windows(self._current_desktop_id, windows, self._anchor)

    def _show_windows(
        self,
        desktop_id: str,
        windows: Sequence[WindowSnapshot],
        anchor: tuple[float, float, float, Position],
    ) -> None:
        if not windows:
            self._cancel_hide_timer()
            self._do_hide()
            return
        anchor_x, icon_w, anchor_y, position = anchor
        icon_name = self._tracker.icon_name_for_desktop(desktop_id)

        self._current_desktop_id = desktop_id
        self._stop_preview_updates()

        # Replace and resize off-screen, including when switching apps while
        # this long-lived popup is already visible.
        self._hide_outline()
        self.hide()
        self._anchor = anchor
        if self._application_icons is not None:
            self._unsubscribe_icons = self._application_icons.subscribe(
                self._fallback_icons_changed
            )
        child = self.get_child()
        if child:
            child.destroy()

        # Horizontal layout for horizontal docks, vertical for vertical
        horizontal = is_horizontal(pos=position)
        orientation = (
            Gtk.Orientation.HORIZONTAL if horizontal else Gtk.Orientation.VERTICAL
        )
        box = Gtk.Box(orientation=orientation, spacing=THUMB_SPACING)

        for window in windows:
            thumb_widget = self._make_thumbnail_for_window(
                window=window, fallback_icon_name=icon_name
            )
            box.pack_start(thumb_widget, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.NONE)
        scroller.set_overlay_scrolling(False)
        # Normally only the dock's main axis overflows. Allow the other axis
        # too so cards remain reachable on unusually small workareas.
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        if horizontal:
            scroller.connect("scroll-event", self._on_horizontal_scroll)
        scroller.set_min_content_width(1)
        scroller.set_min_content_height(1)
        scroller.set_margin_start(POPUP_PADDING)
        scroller.set_margin_end(POPUP_PADDING)
        scroller.set_margin_top(POPUP_PADDING)
        scroller.set_margin_bottom(POPUP_PADDING)
        scroller.add(box)
        self.add(scroller)
        scroller.show_all()

        self._relayout = partial(
            self._resize_popup, box, scroller, anchor_x, icon_w, anchor_y, position
        )
        self._relayout()
        self.show_all()
        if self._preview_service.asynchronous is True:
            self._unsubscribe_preview = self._preview_service.subscribe_ready(
                self._preview_ready
            )
            self._preview_refresh_timer_id = GLib.timeout_add(
                PREVIEW_REFRESH_INTERVAL_MS, self._refresh_preview_images
            )

    def _resize_popup(
        self,
        box: Gtk.Box,
        scroller: Gtk.ScrolledWindow,
        anchor_x: float,
        icon_w: float,
        anchor_y: float,
        position: Position,
    ) -> None:
        """Fit current content to the workarea and retain the dock icon anchor."""
        horizontal = is_horizontal(pos=position)
        bounds = popup_workarea(
            self,
            anchor_x + (icon_w / 2 if horizontal else 0),
            anchor_y + (0 if horizontal else icon_w / 2),
        )
        preferred = box.get_preferred_size()[1]
        size = preview_size(
            content=Size(preferred.width, preferred.height),
            available=Size(
                max(1, bounds.width - 2 * POPUP_PADDING),
                max(1, bounds.height - 2 * POPUP_PADDING),
            ),
            scrollbar=Size(
                scroller.get_vscrollbar().get_preferred_width()[1],
                scroller.get_hscrollbar().get_preferred_height()[1],
            ),
        )
        popup_width = size.width + 2 * POPUP_PADDING
        popup_height = size.height + 2 * POPUP_PADDING

        if position == Position.BOTTOM:
            popup_x = int(anchor_x + icon_w / 2 - popup_width / 2)
            popup_y = int(anchor_y - popup_height - PREVIEW_GAP_PX)
        elif position == Position.TOP:
            popup_x = int(anchor_x + icon_w / 2 - popup_width / 2)
            popup_y = int(anchor_y + PREVIEW_GAP_PX)
        elif position == Position.LEFT:
            popup_x = int(anchor_x + PREVIEW_GAP_PX)
            popup_y = int(anchor_y + icon_w / 2 - popup_height / 2)
        else:  # RIGHT
            popup_x = int(anchor_x - popup_width - PREVIEW_GAP_PX)
            popup_y = int(anchor_y + icon_w / 2 - popup_height / 2)

        popup_pos = clamp_popup(
            self, popup_x, popup_y, popup_width, popup_height, bounds=bounds
        )

        self.resize(popup_width, popup_height)
        self.move(popup_pos.x, popup_pos.y)
        log.debug(
            "preview resized: edge=%s bounds=%s target=%sx%s at=%s",
            position.value,
            bounds,
            popup_width,
            popup_height,
            popup_pos,
        )

    def _make_thumbnail_for_window(
        self, window: WindowSnapshot, fallback_icon_name: str
    ) -> Gtk.Widget:
        """Create a clickable thumbnail widget for a window snapshot."""
        event_box = Gtk.EventBox()
        event_box.get_style_context().add_class("preview-thumb")
        event_box.set_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        event_box.connect("button-press-event", self._on_thumb_click, window.id)
        event_box.connect("enter-notify-event", self._on_thumb_enter, window)
        event_box.connect("leave-notify-event", self._on_thumb_leave)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # Thumbnail image
        thumb_w, thumb_h = thumbnail_size(self._thumbnail_width())
        vbox.set_size_request(thumb_w, -1)
        preview = self._preview_service.capture(
            window.id, width=thumb_w, height=thumb_h
        )
        if preview is not None:
            image = Gtk.Image.new_from_pixbuf(cast(GdkPixbuf.Pixbuf, preview.image))
        else:
            icon = (
                self._application_icons.load(
                    self._current_desktop_id, ICON_FALLBACK_SIZE
                )
                if self._application_icons is not None
                else None
            )
            image = (
                Gtk.Image.new_from_pixbuf(icon)
                if icon is not None
                else Gtk.Image.new_from_icon_name(
                    fallback_icon_name, Gtk.IconSize.DIALOG
                )
            )
            self._fallback_icons[window.id] = icon
        self._thumbnail_images[window.id] = (image, thumb_w, thumb_h, preview)
        image_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        image_frame.get_style_context().add_class("preview-image")
        # Captures preserve their aspect ratio; frame their natural dimensions
        # rather than reserving the full 4:3 capture bounds around the pixels.
        image_frame.set_halign(Gtk.Align.CENTER)
        image_frame.pack_start(image, False, False, 0)
        vbox.pack_start(image_frame, False, False, 0)

        # Window title
        title = window.title
        max_chars = label_max_chars(thumb_w)
        if len(title) > max_chars:
            title = title[: max_chars - 1] + "\u2026"
        label = Gtk.Label(label=title)
        label.get_style_context().add_class("preview-label")
        label.override_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(1, 1, 1, 1))
        # In a vertical Gtk.Box, children can still receive full cross-axis
        # width (thumbnail width). Keep label at natural width so the CSS
        # background chip wraps the actual title text.
        label.set_halign(Gtk.Align.CENTER)
        label.set_hexpand(False)
        # Title is already manually truncated above, so avoid forcing a wide
        # allocation here; letting GTK use natural text width keeps the dark
        # background chip sized to the title instead of thumbnail width.
        vbox.pack_start(label, False, False, 0)

        event_box.add(vbox)
        return event_box

    def _on_thumb_click(
        self, _widget: Gtk.EventBox, _event: Gdk.EventButton, window_id: WindowId
    ) -> bool:
        """Activate the clicked window."""
        self._tracker.activate(window_id)
        self._cancel_hide_timer()
        self._do_hide()
        return True

    def _on_thumb_enter(
        self, widget: Gtk.EventBox, _event: Gdk.EventCrossing, window: WindowSnapshot
    ) -> bool:
        """Highlight the hovered thumbnail and outline its real window, if enabled."""
        # EventBox never sets PRELIGHT itself, so ``.preview-thumb:hover`` needs this.
        if self._thumbnail_outline_enabled():
            widget.set_state_flags(Gtk.StateFlags.PRELIGHT, False)
        if (
            self._outline is not None
            and self._outline_enabled()
            and window.geometry is not None
            and not window.minimized
            and window.visible is not False
            and window.on_current_workspace is not False
        ):
            self._outline.show_around(window.geometry)
            # The overlay is click-through but would still paint over the popup.
            popup_window = self.get_window()
            if popup_window is not None:
                popup_window.raise_()
        return False

    def _on_thumb_leave(self, widget: Gtk.EventBox, event: Gdk.EventCrossing) -> bool:
        if event.detail != Gdk.NotifyType.INFERIOR:
            widget.unset_state_flags(Gtk.StateFlags.PRELIGHT)
            self._hide_outline()
        return False

    def _hide_outline(self) -> None:
        if self._outline is not None:
            self._outline.hide()

    @staticmethod
    def _on_horizontal_scroll(
        scroller: Gtk.ScrolledWindow, event: Gdk.EventScroll
    ) -> bool:
        """Let an ordinary wheel navigate a horizontal-only preview row.

        GTK already handles horizontal gestures, Shift+wheel and vertical
        scrolling. Translate only unmodified vertical input when no vertical
        scrollbar is needed, preserving two-axis navigation on tiny monitors.
        """
        horizontal = scroller.get_hadjustment()
        vertical = scroller.get_vadjustment()
        if (
            event.state & Gdk.ModifierType.SHIFT_MASK
            or horizontal.get_upper() <= horizontal.get_page_size()
            or vertical.get_upper() > vertical.get_page_size()
        ):
            return False
        if event.direction == Gdk.ScrollDirection.UP:
            delta = -1.0
        elif event.direction == Gdk.ScrollDirection.DOWN:
            delta = 1.0
        elif event.direction == Gdk.ScrollDirection.SMOOTH:
            ok, dx, dy = event.get_scroll_deltas()
            if not ok or dx != 0 or dy == 0:
                return False
            delta = dy
        else:
            return False
        horizontal.set_value(
            horizontal.get_value() + delta * horizontal.get_step_increment()
        )
        return True

    def _on_enter(self, _widget: Gtk.Widget, event: Gdk.EventCrossing) -> bool:
        """Keep popup and dock visible while mouse is inside preview."""
        log.debug(f"preview enter: detail={event.detail} mode={event.mode}")
        self._cancel_hide_timer()
        if self._autohide:
            self._autohide.on_mouse_enter()
        return False

    def _on_leave(self, _widget: Gtk.Widget, event: Gdk.EventCrossing) -> bool:
        """Start hide timer when mouse leaves popup."""
        # GTK crossing event detail types:
        #
        # GTK uses a tree of internal windows (GdkWindow). When a parent
        # widget contains child widgets -- like our preview popup containing
        # thumbnail EventBox widgets -- mouse movement between parent and
        # child generates crossing events.
        #
        # When the mouse moves from the popup background TO a thumbnail:
        #   - The popup receives leave-notify with detail=INFERIOR
        #   - This means "mouse went to a child widget"
        #   - The mouse is still visually inside the popup
        #
        # When the mouse moves genuinely outside the popup:
        #   - The popup receives leave-notify with detail=NONLINEAR
        #   - This means "mouse left for a completely different window"
        #
        # We ignore INFERIOR leaves because hiding the popup when the
        # user hovers over a thumbnail would make it impossible to
        # click on any thumbnail.
        if event.detail == Gdk.NotifyType.INFERIOR:
            log.debug("preview leave: INFERIOR (ignored)")
            return False
        log.debug(f"preview leave: detail={event.detail} mode={event.mode}")
        self._schedule_hide()
        return False

    def schedule_hide(self) -> None:
        """Public method for dock_window to start the hide timer."""
        log.debug("preview schedule_hide (from dock_window)")
        self._schedule_hide()

    def cancel_hide(self) -> None:
        """Keep the current preview open when returning to its dock icon."""
        self._cancel_hide_timer()

    def _schedule_hide(self) -> None:
        """Hide after a grace period (lets user move mouse to popup)."""
        self._cancel_hide_timer()
        log.debug("preview: scheduling hide in %sms", PREVIEW_HIDE_DELAY_MS)
        self._hide_timer_id = GLib.timeout_add(PREVIEW_HIDE_DELAY_MS, self._do_hide)

    def _do_hide(self) -> bool:
        log.debug("preview: hiding")
        self._hide_timer_id = 0
        self._current_desktop_id = ""
        self._anchor = None
        self._stop_preview_updates()
        self._hide_outline()
        self.hide()
        self._release_dock_autohide_if_needed()
        return False

    def _refresh_preview_images(self) -> bool:
        if not self.get_visible() or not self._thumbnail_images:
            self._preview_refresh_timer_id = 0
            return False
        size_changed = False
        for window_id, (_, width, height, previous) in tuple(
            self._thumbnail_images.items()
        ):
            preview = self._preview_service.capture(
                window_id, width=width, height=height
            )
            if preview is not None and preview is not previous:
                size_changed |= self._install_preview(window_id, width, height, preview)
        if size_changed and self._relayout is not None:
            self._relayout()
        return True

    def _preview_ready(
        self, window_id: WindowId, width: int, height: int, preview: PreviewImage
    ) -> None:
        if not self.get_visible():
            return
        size_changed = self._install_preview(window_id, width, height, preview)
        if size_changed and self._relayout is not None:
            self._relayout()

    def _install_preview(
        self, window_id: WindowId, width: int, height: int, preview: PreviewImage
    ) -> bool:
        current = self._thumbnail_images.get(window_id)
        if current is None:
            return False
        image, requested_width, requested_height, previous = current
        if (width, height) != (
            requested_width,
            requested_height,
        ) or preview is previous:
            return False
        image.set_from_pixbuf(cast(GdkPixbuf.Pixbuf, preview.image))
        self._thumbnail_images[window_id] = (image, width, height, preview)
        self._fallback_icons.pop(window_id, None)
        return previous is None or (preview.width, preview.height) != (
            previous.width,
            previous.height,
        )

    def _fallback_icons_changed(self, desktop_id: str | None) -> None:
        if (
            not self.get_visible()
            or self._application_icons is None
            or not self._current_desktop_id
            or (desktop_id is not None and desktop_id != self._current_desktop_id)
        ):
            return
        icon = self._application_icons.load(
            self._current_desktop_id, ICON_FALLBACK_SIZE
        )
        if icon is None:
            return
        size_changed = False
        for window_id, previous_icon in tuple(self._fallback_icons.items()):
            if icon is not previous_icon and window_id in self._thumbnail_images:
                image, _width, _height, preview = self._thumbnail_images[window_id]
                if preview is None:
                    size_changed |= previous_icon is None or (
                        previous_icon.get_width(),
                        previous_icon.get_height(),
                    ) != (icon.get_width(), icon.get_height())
                    image.set_from_pixbuf(icon)
                    self._fallback_icons[window_id] = icon
        if size_changed and self._relayout is not None:
            self._relayout()

    def _stop_preview_updates(self) -> None:
        self._relayout = None
        if self._unsubscribe_preview is not None:
            self._unsubscribe_preview()
            self._unsubscribe_preview = None
        if self._unsubscribe_icons is not None:
            self._unsubscribe_icons()
            self._unsubscribe_icons = None
        if self._preview_refresh_timer_id:
            GLib.source_remove(self._preview_refresh_timer_id)
            self._preview_refresh_timer_id = 0
        self._thumbnail_images.clear()
        self._fallback_icons.clear()

    def _on_destroy(self, _widget: Gtk.Widget) -> None:
        self._cancel_hide_timer()
        self._stop_preview_updates()

    def _cancel_hide_timer(self) -> None:
        if self._hide_timer_id:
            GLib.source_remove(self._hide_timer_id)
            self._hide_timer_id = 0

    def _release_dock_autohide_if_needed(self) -> None:
        """Let autohide continue once preview is gone and pointer is off-dock.

        Preview/autohide policy in simple terms:

        - preview visible => dock stays visible
        - preview hidden => dock may autohide
        - leaving dock should schedule preview hide when preview is visible
        - autohide should trigger when the preview actually finishes hiding,
          not at the first dock leave

        In practice this means PreviewPopup is the final authority for ending
        the combined dock+preview interaction. Dock leave only starts the
        preview grace timer. When the preview truly disappears, this method
        checks whether the pointer is already back on the dock; if it is not,
        autohide is allowed to continue.
        """
        if not self._autohide:
            return
        if self._pointer_inside_dock and self._pointer_inside_dock():
            return
        self._autohide.on_mouse_leave()

    @property
    def current_desktop_id(self) -> str:
        return self._current_desktop_id
