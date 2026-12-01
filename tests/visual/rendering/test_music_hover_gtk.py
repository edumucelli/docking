"""Exercise the playback row with native mouse input and real GTK widgets."""

from dataclasses import replace
from unittest.mock import MagicMock

import cairo
import pytest
from gi.repository import Gtk

import docking.applets.music.applet as music_mod
from docking.core.config import Config, HideMode
from docking.core.position import Position, is_horizontal
from docking.core.theme import Theme
from docking.platform.environment import is_x11_backend
from docking.platform.model import AnimationTickResult
from docking.ui.autohide import HideState
from docking.ui.dock_window import DockWindow
from docking.ui.hover_actions import GAP_PX
from docking.ui.input_controller import DockInputController
from docking.ui.renderer import DockRenderer
from tests.applets.inline_worker import InlineSerialWorker
from tests.applets.test_music import _make_applet, _state
from tests.ui.preview_support import settle_gtk
from tests.visual.backends.x11.run import Pointer
from tests.visual.rendering.support import surface_image

pytestmark = pytest.mark.visual


@pytest.mark.parametrize("position", list(Position))
def test_hover_controls_stay_clickable_until_the_pointer_leaves(monkeypatch, position):
    if not Gtk.init_check()[0]:
        pytest.skip("GTK display required")
    if not is_x11_backend():
        pytest.skip("X11 input required")
    from docking.platform.backends.x11.services.surface import X11SurfaceService

    config = Config(
        position=position.value, hide_mode=HideMode.AUTOHIDE.value, hide_delay_ms=0
    )
    monkeypatch.setattr(music_mod, "SerialWorker", InlineSerialWorker)
    monkeypatch.setattr(Gtk, "main_quit", lambda *_args: None)
    state = _state(can_go_previous=False)
    applet, backend, _resolver = _make_applet(monkeypatch, state, config=config)
    model = MagicMock()
    model.visible_items.return_value = [applet.item]
    model.get_applet.return_value = applet
    model.tick_animations.return_value = AnimationTickResult(
        changed=False, active=False
    )
    surface = X11SurfaceService()
    dock = DockWindow(
        config=config,
        model=model,
        renderer=DockRenderer(),
        theme=Theme(),
        window_tracker=MagicMock(),
        preview_service=MagicMock(),
        surface_service=surface,
        session_backend=MagicMock(),
    )
    dnd = MagicMock(drag_index=-1, drop_insert_index=-1, drop_target_id="")
    controller = DockInputController(
        window=dock,
        interactions=MagicMock(),
        dnd=dnd,
        application_launcher=MagicMock(),
        target_service=MagicMock(),
    )
    controls = dock.interaction.hover_actions
    pointer = Pointer()
    try:
        pointer.move(200, 200)
        controller.start()
        applet.start(notify=controller._on_model_changed)
        dock.show_all()
        settle_gtk()
        assert controls._popup is None

        draw_rect = (
            dock.current_or_build_geometry_frame()
            .geometry_for_item(applet.item)
            .draw_rect
        )
        _, origin_x, origin_y = dock.get_window().get_origin()
        x = int(origin_x + draw_rect.x + draw_rect.w / 2)
        y = int(origin_y + draw_rect.y + draw_rect.h / 2)
        pointer.move(x, y)
        for _ in range(5):
            settle_gtk()
            if controls._popup is not None:
                break

        popup = controls._popup
        assert popup is not None
        settle_gtk()
        previous, toggle, next_track = popup.get_child().get_children()
        assert not previous.get_sensitive()
        assert [
            b.get_accessible().get_name() for b in (previous, toggle, next_track)
        ] == [
            "Previous",
            "Pause",
            "Next",
        ]
        frame = dock.current_or_build_geometry_frame()
        icon = frame.geometry_for_item(applet.item).draw_rect
        initial_anchor = dock.popup_anchor_for_item(applet.item, frame)
        if is_horizontal(pos=position):
            pointer.move(origin_x + icon.x + icon.w // 6, y)
        else:
            pointer.move(x, origin_y + icon.y + icon.h // 6)
        settle_gtk()
        anchor = dock.popup_anchor_for_item(
            applet.item, dock.current_or_build_geometry_frame()
        )
        assert anchor != initial_anchor
        assert controls._popup is popup

        _, popup_x, popup_y = popup.get_window().get_origin()
        width, height = popup.get_size()
        pixels = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        popup.draw(cairo.Context(pixels))
        alpha = surface_image(pixels).getchannel("A")
        for side in (0, width - 1):
            assert alpha.getpixel((side, 0)) < 16
            assert alpha.getpixel((side, height - 1)) < 16
            assert alpha.getpixel((side, height // 2)) > 64
        gap = {
            Position.BOTTOM: anchor.y - popup_y - height,
            Position.TOP: popup_y - anchor.y,
            Position.LEFT: popup_x - anchor.x,
            Position.RIGHT: anchor.x - popup_x - width,
        }[position]
        assert gap == GAP_PX
        if is_horizontal(pos=position):
            assert abs(anchor.x - (popup_x + width / 2)) <= 1
        else:
            assert abs(anchor.y - (popup_y + height / 2)) <= 1
        gap_x, gap_y = {
            Position.BOTTOM: (anchor.x, anchor.y - gap // 2),
            Position.TOP: (anchor.x, anchor.y + gap // 2),
            Position.LEFT: (anchor.x + gap // 2, anchor.y),
            Position.RIGHT: (anchor.x - gap // 2, anchor.y),
        }[position]
        pointer.move(gap_x, gap_y)
        settle_gtk()
        assert controls._popup is popup

        def click(button):
            bx, by = button.translate_coordinates(popup, 0, 0)
            pointer.move(
                popup_x + bx + button.get_allocated_width() // 2,
                popup_y + by + button.get_allocated_height() // 2,
            )
            settle_gtk()
            pointer.click()
            settle_gtk()

        click(previous)
        backend.previous_track.assert_not_called()
        backend.poll.return_value = replace(
            state, playback_status="Paused", can_go_previous=True
        )
        click(toggle)
        backend.play_pause.assert_called_once_with(state)
        assert toggle.get_accessible().get_name() == "Play"
        assert controls._popup is popup
        assert dock.autohide.state == HideState.VISIBLE

        click(next_track)
        backend.next_track.assert_called_once()
        click(previous)
        backend.previous_track.assert_called_once()
        assert controls._popup is popup

        pointer.move(x, y)
        settle_gtk()
        settle_gtk()
        assert controls._popup is popup

        pointer.move(200, 200)
        for _ in range(8):
            settle_gtk()
            if dock.autohide.state == HideState.HIDDEN:
                break
        assert controls._popup is None
        assert dock.autohide.state == HideState.HIDDEN
    finally:
        pointer.close()
        applet.stop()
        dock.preview.destroy()
        dock.destroy()
        surface.stop()
