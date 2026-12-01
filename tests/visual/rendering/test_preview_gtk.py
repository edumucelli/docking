"""Preview regressions verified against actual asynchronous GTK allocations."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from gi.repository import Gdk, GdkPixbuf, Gtk

from docking.core.items import DockItem
from docking.core.position import Position
from docking.platform.backends.base import PreviewImage, Rect, WindowId
from docking.ui.hover import HoverManager
from docking.ui.preview import POPUP_PADDING
from tests.ui.preview_support import PreviewHarness, settle_gtk

pytestmark = pytest.mark.visual


def _wait_for_gtk(condition: Callable[[], bool]) -> None:
    for _ in range(25):
        if condition():
            return
        settle_gtk()
    assert condition(), "GTK condition did not converge"


@pytest.fixture
def preview():
    if not Gtk.init_check()[0]:
        pytest.skip("GTK display required; run under xvfb-run")
    harness = PreviewHarness()
    yield harness
    harness.close()


def test_visible_popup_displays_asynchronous_capture_when_it_arrives(preview):
    capture = preview.popup._preview_service
    capture.asynchronous = True
    capture.capture.return_value = None
    preview.show(1)
    image = preview.cards[0].get_child().get_children()[0].get_children()[0]
    assert image.get_pixbuf() is None
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 20, 10)
    pixbuf.fill(0xFF0000FF)
    capture.capture.return_value = PreviewImage(pixbuf, 20, 10)

    for _ in range(10):
        settle_gtk()

    assert image.get_pixbuf() is not None
    assert image.get_pixbuf().get_pixels()[:4] == b"\xff\x00\x00\xff"
    preview.popup._do_hide()
    calls = capture.capture.call_count
    for _ in range(3):
        settle_gtk()
    assert capture.capture.call_count == calls
    assert preview.popup._preview_refresh_timer_id == 0


@pytest.mark.parametrize("size", [(200, 150), (200, 106), (75, 150)])
def test_thumbnail_highlight_touches_image_on_every_side(preview, size):
    width, height = size
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, width, height)
    pixbuf.fill(0x4684DCFF)
    preview.popup._preview_service.capture.return_value = PreviewImage(
        pixbuf, width, height
    )
    preview.popup.set_thumbnail_outline_enabled(lambda: True)
    preview.show(1)
    card = preview.cards[0]
    frame, label = card.get_child().get_children()
    image = frame.get_children()[0]
    event = Gdk.Event.new(Gdk.EventType.ENTER_NOTIFY)
    card.emit("enter-notify-event", event)
    settle_gtk()

    style = frame.get_style_context()
    border = style.get_border(style.get_state())
    color = style.get_border_color(style.get_state())
    assert (border.top, border.right, border.bottom, border.left) == (2, 2, 2, 2)
    assert color.alpha > 0
    x, y = image.translate_coordinates(frame, 0, 0)
    assert x == 2 and y == 2
    assert frame.get_allocated_width() - x - image.get_allocated_width() == 2
    assert frame.get_allocated_height() - y - image.get_allocated_height() == 2
    assert image.get_allocated_width() == width
    assert image.get_allocated_height() == height
    assert frame.get_allocated_width() == width + 4
    assert frame.get_allocated_height() == height + 4
    _, frame_y = frame.translate_coordinates(card, 0, 0)
    _, label_y = label.translate_coordinates(card, 0, 0)
    assert label_y >= frame_y + frame.get_allocated_height()
    label_style = label.get_style_context()
    assert label_style.get_border(label_style.get_state()).top == 0


def test_preview_completions_update_only_the_matching_open_card(preview):
    capture = preview.popup._preview_service
    capture.asynchronous = True
    capture.capture.return_value = None
    preview.show(2)
    (first, (image, width, height, _)), (second, (other, *_)) = (
        preview.popup._thumbnail_images.items()
    )
    (completed,), _ = capture.subscribe_ready.call_args
    calls = capture.capture.call_count
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 20, 10)
    frame = PreviewImage(pixbuf, 20, 10)

    completed(first, width + 1, height, frame)
    assert image.get_pixbuf() is None
    completed(first, width, height, frame)
    assert image.get_pixbuf() == pixbuf
    assert other.get_pixbuf() is None
    assert capture.capture.call_count == calls

    preview.popup._do_hide()
    capture.subscribe_ready.return_value.assert_called_once_with()
    completed(second, width, height, frame)
    assert other.get_pixbuf() is None

    preview.show(1)
    ((replacement, *_),) = preview.popup._thumbnail_images.values()
    completed(second, width, height, frame)
    assert replacement.get_pixbuf() is None


def test_synchronous_preview_does_not_add_capture_polling(preview):
    capture = preview.popup._preview_service
    capture.asynchronous = False
    preview.show(1)
    calls = capture.capture.call_count
    for _ in range(3):
        settle_gtk()
    assert capture.capture.call_count == calls
    assert preview.popup._preview_refresh_timer_id == 0


@pytest.mark.parametrize("position", list(Position))
@pytest.mark.parametrize("bounds", [Rect(0, 0, 1280, 800), Rect(0, 0, 180, 140)])
def test_asynchronous_capture_resizes_and_reanchors_popup(preview, position, bounds):
    preview.bounds = bounds
    capture = preview.popup._preview_service
    capture.asynchronous = True
    full_capture = capture.capture.return_value
    preview.show(1, position)
    expected_size = preview.popup.get_size()
    expected_position = preview.popup.get_position()

    capture.capture.return_value = None
    preview.show(1, position)
    fallback_height = preview.popup.get_size().height
    capture.capture.return_value = full_capture
    for _ in range(5):
        settle_gtk()

    assert preview.popup.get_size() == expected_size
    assert preview.popup.get_position() == expected_position
    assert preview.popup.get_size().height > fallback_height
    preview.assert_bounded()
    if bounds.width == 1280:
        preview.assert_card_visible(0)
        assert not preview.scroller.get_hscrollbar().get_child_visible()
        assert not preview.scroller.get_vscrollbar().get_child_visible()

    # A later change in window proportions must also shrink the popup.
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 200, 80)
    pixbuf.fill(0x4684DCFF)
    capture.capture.return_value = PreviewImage(pixbuf, 200, 80)
    for _ in range(5):
        settle_gtk()
    assert preview.popup.get_size().height < expected_size.height
    preview.assert_bounded()
    frame = preview.cards[0].get_child().get_children()[0]
    assert frame.get_allocated_height() == 84


@pytest.mark.parametrize("position", list(Position))
def test_late_fallback_artwork_resizes_and_reanchors_popup(preview, position):
    popup = preview.popup
    popup._preview_service.capture.return_value = None
    icons = MagicMock()
    icons.load.return_value = None
    popup.set_application_icons(icons)
    preview.show(1, position)
    card = preview.cards[0]
    image = card.get_child().get_children()[0].get_children()[0]
    relayout = MagicMock(wraps=popup._relayout)
    popup._relayout = relayout
    callback = icons.subscribe.call_args.args[0]

    for height in (64, 32, 32):
        previous_height = image.get_allocated_height()
        previous_size = popup.get_size()
        _, previous_y = popup.get_position()
        icon = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 64, height)
        icon.fill(0x2288CCFF)
        icons.load.return_value = icon
        callback("test.desktop")
        for _ in range(3):
            settle_gtk()

        assert image.get_pixbuf() is icon
        assert image.get_allocated_height() == height
        preview.assert_bounded()
        preview.assert_card_visible(0)
        assert not preview.scroller.get_hscrollbar().get_child_visible()
        assert not preview.scroller.get_vscrollbar().get_child_visible()
        _, popup_y = popup.get_position()
        if height > previous_height:
            assert popup.get_size().height > previous_size.height
        elif height < previous_height:
            assert popup.get_size().height < previous_size.height
        if position == Position.TOP or height == previous_height:
            assert popup_y == previous_y
        elif height > previous_height:
            assert popup_y < previous_y
        else:
            assert popup_y > previous_y
        assert relayout.call_count == (1 if height == 64 else 2)

    popup.hide()
    assert popup._relayout is None
    callback("test.desktop")
    assert relayout.call_count == 2


@pytest.fixture
def preview_hover(preview):
    """Real hover/popup timers with only dock geometry and services simulated."""
    item = DockItem(
        desktop_id="test.desktop", name="Test", is_running=True, instance_count=8
    )
    window = MagicMock()
    window.dock_hovered = True
    window.cursor_x, window.cursor_y = 600, 740
    window.get_realized.return_value = True
    window.get_position.return_value = (0, 0)
    window.autohide.enabled = False
    frame = SimpleNamespace(
        hover_item_at_point=lambda *_: item,
        geometry_for_item=lambda _: SimpleNamespace(
            draw_rect=SimpleNamespace(x=600, y=740, w=48, h=48)
        ),
    )
    config = SimpleNamespace(
        window_preview_thumbnails_enabled=True, pos=Position.BOTTOM
    )
    hover = HoverManager(
        window=window,
        config=config,
        model=MagicMock(),
        theme=MagicMock(),
        tooltip=MagicMock(),
        geometry_builder=SimpleNamespace(build_frame=lambda: frame),
    )
    hover.set_preview(preview.popup)
    hover.hovered_item = item  # Retained during dock-to-preview handoff.
    yield hover, config
    hover.cancel()


@pytest.mark.parametrize("position", list(Position))
def test_same_icon_reentry_after_activation_reopens_real_popup(
    preview, preview_hover, position
):
    hover, config = preview_hover
    config.pos = position
    preview.show(8, position)
    preview.popup.schedule_hide()
    preview.click_card(0)
    assert not preview.popup.get_visible()
    assert preview.popup.current_desktop_id == ""
    assert preview.popup._hide_timer_id == 0

    hover.update(600)
    assert hover._preview_timer_id != 0
    for _ in range(7):
        settle_gtk()

    assert preview.popup.get_visible()
    assert preview.popup.current_desktop_id == "test.desktop"
    assert len(preview.cards) == 8
    preview.assert_bounded()


@pytest.mark.parametrize("position", list(Position))
def test_same_icon_handback_keeps_real_popup_and_scroll_position(
    preview, preview_hover, position
):
    hover, _config = preview_hover
    preview.show(8, position)
    preview.scroll_to(last=True, position=position)
    scroller = preview.scroller
    adjustment = (
        scroller.get_hadjustment()
        if position in (Position.TOP, Position.BOTTOM)
        else scroller.get_vadjustment()
    )
    previous = adjustment.get_value()
    assert previous > 0
    preview.popup.schedule_hide()

    hover.update(600)
    assert hover._preview_timer_id == 0
    assert preview.popup._hide_timer_id == 0
    for _ in range(7):
        settle_gtk()

    assert preview.popup.get_visible()
    assert preview.scroller is scroller
    assert adjustment.get_value() == previous


def test_model_change_updates_window_cards_and_restores_tooltip(preview, preview_hover):
    hover, _config = preview_hover
    preview.show(8)
    scroller = preview.scroller
    adjustment = scroller.get_hadjustment()
    _wait_for_gtk(lambda: adjustment.get_upper() > adjustment.get_page_size() > 0)
    adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
    scroll = adjustment.get_value()
    assert scroll > 0

    hover.on_model_changed()
    assert preview.scroller is scroller
    assert scroller.get_hadjustment().get_value() == scroll

    preview.tracker.list_preview_windows.return_value = (
        preview.tracker.list_preview_windows.return_value[:1]
    )
    hover.on_model_changed()
    assert len(preview.cards) == 1

    preview.tracker.list_preview_windows.return_value = []
    hover.hovered_item.is_running = False
    hover.hovered_item.instance_count = 0
    hover.on_model_changed()
    hover.update(600)
    assert not preview.popup.get_visible()
    hover._tooltip.update.assert_called_once()


def test_window_reconciliation_keeps_pending_preview_hide(preview):
    # Leave the Xvfb pointer outside the popup while the hide is pending.
    preview.show(2, Position.TOP)
    autohide = MagicMock()
    preview.popup.set_autohide(autohide)
    preview.popup.schedule_hide()
    source_id = preview.popup._hide_timer_id
    assert source_id != 0

    windows = preview.tracker.list_preview_windows.return_value
    preview.tracker.list_preview_windows.return_value = windows[:1]
    preview.popup.reconcile_windows()

    assert len(preview.cards) == 1
    assert preview.popup._hide_timer_id == source_id
    _wait_for_gtk(lambda: not preview.popup.get_visible())
    autohide.on_mouse_leave.assert_called_once_with()


@pytest.mark.parametrize("position", list(Position))
@pytest.mark.parametrize("count", [1, 2, 8])
def test_actual_popup_fits_and_only_overflowing_axis_scrolls(preview, position, count):
    # Given real thumbnails on each dock edge, when GTK finishes allocating.
    preview.show(count, position)

    # Then the complete surface fits and small groups retain natural size.
    preview.assert_bounded()
    assert len(preview.cards) == count
    scroller = preview.scroller
    horizontal = position in (Position.TOP, Position.BOTTOM)
    assert scroller.get_hscrollbar().get_child_visible() == (count == 8 and horizontal)
    assert scroller.get_vscrollbar().get_child_visible() == (
        count == 8 and not horizontal
    )
    if count == 1:
        card = preview.cards[0].get_preferred_size()[1]
        assert tuple(preview.popup.get_size()) == (
            card.width + 2 * POPUP_PADDING,
            card.height + 2 * POPUP_PADDING,
        )


@pytest.mark.parametrize("position", list(Position))
def test_reused_popup_grows_shrinks_and_resets_scroll(preview, position):
    preview.show(1, position)
    original = tuple(preview.popup.get_size())
    for count in (8, 3, 1, 2, 1):
        preview.show(count, position)
        preview.assert_bounded()
        assert preview.scroller.get_hadjustment().get_value() == 0
        assert preview.scroller.get_vadjustment().get_value() == 0
        if count == 8:
            preview.scroll_to(last=True, position=position)
        if count == 1:
            assert tuple(preview.popup.get_size()) == original


@pytest.mark.parametrize("position", list(Position))
def test_scroll_to_first_and_last_cards_then_activate(preview, position):
    for last in (True, False):
        preview.show(8, position)
        preview.scroll_to(last=last, position=position)
        preview.assert_card_visible(-1 if last else 0)
        preview.click_card(-1 if last else 0)
        preview.tracker.activate.assert_called_with(WindowId.x11(8 if last else 1))
        assert not preview.popup.get_visible()


@pytest.mark.parametrize("position", list(Position))
def test_small_offset_workarea_can_scroll_both_axes(preview, position):
    preview.bounds = Rect(200, 80, 180, 140)
    preview.show(8, position)
    preview.assert_bounded()
    assert preview.scroller.get_hscrollbar().get_child_visible()
    assert preview.scroller.get_vscrollbar().get_child_visible()


def test_scrollbar_interaction_does_not_release_autohide(preview):
    controller = MagicMock()
    preview.popup.set_autohide(controller)
    preview.show(8)
    event = Gdk.Event.new(Gdk.EventType.LEAVE_NOTIFY)
    event.detail = Gdk.NotifyType.INFERIOR
    event.mode = Gdk.CrossingMode.NORMAL
    preview.popup.emit("leave-notify-event", event)
    preview.scroll_to(last=True, position=Position.BOTTOM)
    settle_gtk()
    assert preview.popup._hide_timer_id == 0
    controller.on_mouse_leave.assert_not_called()


def test_preview_keeps_transparent_background_around_cards(preview):
    import cairo

    from tests.visual.rendering.support import surface_image

    preview.show(1)
    width, height = preview.popup.get_size()
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    preview.popup.draw(cairo.Context(surface))
    pixels = surface_image(surface)
    # Preserve the original floating thumbnails, not a solid panel behind them.
    assert pixels.getpixel((4, height // 2))[3] == 0
    assert pixels.getpixel((0, 0))[3] == 0
    assert pixels.getpixel((width // 2, height // 2))[3] == 255


@pytest.mark.parametrize(
    "direction", [Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.SMOOTH]
)
def test_vertical_wheel_scrolls_horizontal_preview_row(preview, direction):
    preview.show(8, Position.BOTTOM)
    event = Gdk.Event.new(Gdk.EventType.SCROLL)
    event.direction = direction
    event.state = Gdk.ModifierType(0)
    event.delta_x = 0
    event.delta_y = 0.5
    assert preview.scroller.emit("scroll-event", event)
    assert preview.scroller.get_hadjustment().get_value() > 0
    assert preview.scroller.get_vadjustment().get_value() == 0


@pytest.mark.parametrize(
    "shift,dx,dy", [(True, 0, 1), (False, 1, 0), (False, 0.5, 1), (False, 0, 0)]
)
def test_native_horizontal_and_shift_gestures_are_not_translated(
    preview, shift, dx, dy
):
    preview.show(8)
    event = Gdk.Event.new(Gdk.EventType.SCROLL)
    event.direction = Gdk.ScrollDirection.SMOOTH
    event.state = Gdk.ModifierType.SHIFT_MASK if shift else Gdk.ModifierType(0)
    event.delta_x, event.delta_y = dx, dy
    assert not preview.popup._on_horizontal_scroll(preview.scroller, event)


def test_two_axis_overflow_keeps_native_vertical_wheel(preview):
    preview.bounds = Rect(0, 0, 180, 140)
    preview.show(8)
    event = Gdk.Event.new(Gdk.EventType.SCROLL)
    event.direction = Gdk.ScrollDirection.DOWN
    event.state = Gdk.ModifierType(0)
    assert not preview.popup._on_horizontal_scroll(preview.scroller, event)
