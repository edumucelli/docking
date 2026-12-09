"""Tests for the Clippy clipboard history applet."""

from unittest.mock import MagicMock

import pytest

import docking.applets.clippy.applet as clippy_mod
from docking.applets.clippy.applet import ClippyApplet
from docking.applets.clippy.state import (
    DEFAULT_MAX_ENTRIES,
    MAX_MAX_ENTRIES,
    Clip,
    _truncate,
    add_clip,
    normalize_max_entries,
    parse_hex_color,
    trim_clips,
)
from docking.core.config import Config


class TestTruncate:
    def test_short_text_unchanged(self):
        assert _truncate("hello") == "hello"

    def test_long_text_truncated(self):
        result = _truncate("a" * 60)
        assert len(result) == 53  # 50 + "..."
        assert result.endswith("...")

    def test_newlines_replaced(self):
        assert _truncate("line1\nline2\ttab") == "line1 line2 tab"

    def test_strips_whitespace(self):
        assert _truncate("  hello  ") == "hello"


class TestClipHistory:
    @pytest.mark.parametrize("cap", [0, "0", 0.0])
    def test_zero_cap_does_not_retain_clipboard_text(self, cap):
        applet = ClippyApplet(
            48, config=Config(applet_prefs={"clippy": {"max_entries": cap}})
        )
        clipboard = MagicMock()
        applet._clipboard = clipboard

        applet.add_clip("private text")
        applet.add_clip("")
        applet.on_clicked()

        assert applet._clips == []
        assert applet._cur_position == 0
        assert "empty" in applet.item.name.lower()
        assert len(applet.get_menu_items()) == 4
        clipboard.set_text.assert_not_called()

    def test_add_clip(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("first")
        d.add_clip("second")
        assert d._clips == [Clip(text="first"), Clip(text="second")]

    def test_dedup_moves_to_end(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("a")
        d.add_clip("b")
        d.add_clip("a")
        assert d._clips == [Clip(text="b"), Clip(text="a")]

    def test_cap_at_max_entries(self):
        d = ClippyApplet(48, config=Config())
        d._max_entries = 3
        for i in range(5):
            d.add_clip(str(i))
        assert len(d._clips) == 3
        assert d._clips == [Clip(text="2"), Clip(text="3"), Clip(text="4")]

    def test_position_tracks_newest(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("a")
        assert d._cur_position == 1
        d.add_clip("b")
        assert d._cur_position == 2


class TestClipScroll:
    def test_scroll_up_decrements(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("a")
        d.add_clip("b")
        d.add_clip("c")
        assert d._cur_position == 3
        d.on_scroll(direction_up=True)
        assert d._cur_position == 2

    def test_scroll_wraps_around(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("a")
        d.add_clip("b")
        d._cur_position = 1
        d.on_scroll(direction_up=True)
        assert d._cur_position == 2  # wraps to end

    def test_scroll_down_increments(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("a")
        d.add_clip("b")
        d._cur_position = 1
        d.on_scroll(direction_up=False)
        assert d._cur_position == 2

    def test_scroll_empty_noop(self):
        d = ClippyApplet(48, config=Config())
        d.on_scroll(direction_up=True)  # no crash
        assert d._cur_position == 0


class TestClipMenu:
    def test_empty_still_offers_tracking_controls(self):
        d = ClippyApplet(48, config=Config())
        assert [item.get_label() for item in d.get_menu_items()] == [
            "Enable Clipboard Tracking",
            "Track Mouse Selections",
            "Track Images",
            "Maximum Entries",
        ]

    def test_returns_clips_newest_first(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("old")
        d.add_clip("new")
        history = d.get_menu_items()[0]
        assert history.get_label() == "Clipboard History"
        items = history.get_submenu().get_children()
        assert items[0].get_label() == "new"
        assert items[1].get_label() == "old"

    def test_clear_empties_list(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("text")
        d._clear()
        assert d._clips == []
        assert d._cur_position == 0

    def test_remove_entry_keeps_other_clips_and_clipboard(self, monkeypatch):
        applet = ClippyApplet(48, config=Config())
        clipboard = MagicMock()
        monkeypatch.setattr(clippy_mod.Gtk.Clipboard, "get", lambda _: clipboard)
        monkeypatch.setattr(clippy_mod.Gdk.Display, "get_default", lambda: None)
        applet.start(lambda: None)
        clipboard.reset_mock()
        applet.add_clip("keep")
        applet.add_clip("remove")
        (selection,) = applet._selections
        pending = (selection, selection.generation)
        history = applet.get_menu_items()[0].get_submenu()
        remove = history.get_children()[-1].get_submenu()

        remove.get_children()[0].activate()
        applet._on_text(clipboard, "remove", pending)

        assert [clip.text for clip in applet._clips] == ["keep"]
        assert applet._cur_position == 1
        assert clipboard.mock_calls == []

        applet._on_text(clipboard, "later", pending)
        assert [clip.text for clip in applet._clips] == ["keep", "later"]

        applet._on_owner_change(clipboard, None, selection)
        applet._on_text(clipboard, "remove", (selection, selection.generation))
        assert [clip.text for clip in applet._clips] == ["keep", "later", "remove"]
        applet.stop()


class TestClipRendering:
    def test_creates_with_icon(self):
        d = ClippyApplet(48, config=Config())
        assert d.item.icon is not None

    def test_tooltip_empty(self):
        d = ClippyApplet(48, config=Config())
        d.create_icon(48)
        assert "empty" in d.item.name.lower()

    def test_tooltip_shows_current_clip(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("hello world")
        d.refresh_tooltip()
        assert "hello world" in d.item.name

    def test_tooltip_updates_on_scroll(self):
        # Given two clips
        d = ClippyApplet(48, config=Config())
        d.add_clip("first")
        d.add_clip("second")
        d.refresh_tooltip()
        assert "second" in d.item.name

        # When scroll up (to older clip)
        d.on_scroll(direction_up=True)

        # Then tooltip reflects older clip immediately
        assert "first" in d.item.name

    def test_scroll_down_wraps_and_updates_tooltip(self):
        d = ClippyApplet(48, config=Config())
        d.add_clip("a")
        d.add_clip("b")
        d._cur_position = 2  # at "b"
        d.on_scroll(direction_up=False)  # wraps to "a"
        assert d._cur_position == 1
        # create_icon is called by present inside on_scroll
        # so item.name should already be updated
        assert "a" in d.item.name


class TestClipLifecycle:
    def test_loads_max_entries_from_config(self):
        applet = ClippyApplet(
            48, config=Config(applet_prefs={"clippy": {"max_entries": 7}})
        )
        assert applet._max_entries == 7

    @pytest.mark.parametrize(
        ("stored", "expected"),
        [
            (-1, 1),  # used to raise IndexError on every single copy
            (0, 0),
            ("15", 15),  # used to raise TypeError on every copy
            ("not a number", DEFAULT_MAX_ENTRIES),
            (None, DEFAULT_MAX_ENTRIES),
            (float("nan"), DEFAULT_MAX_ENTRIES),
            (float("inf"), DEFAULT_MAX_ENTRIES),
            (True, DEFAULT_MAX_ENTRIES),
            (10**9, MAX_MAX_ENTRIES),
        ],
    )
    def test_normalize_max_entries_survives_config_file_values(self, stored, expected):
        """A raw cap left the applet unable to record a single clipboard change."""
        assert normalize_max_entries(stored) == expected

    def test_negative_persisted_cap_still_records_clips(self):
        applet = ClippyApplet(
            48, config=Config(applet_prefs={"clippy": {"max_entries": -1}})
        )

        applet.add_clip("first")
        applet.add_clip("second")

        assert applet._clips == [Clip(text="second")]

    def test_add_clip_tolerates_a_zero_cap(self):
        """The pop loop must stop at the empty list whatever the cap is."""
        assert add_clip(clips=[], clip=Clip(text="hi"), max_entries=-5) == ([], 0)

    def test_on_clicked_copies_current_clip_when_available(self):
        applet = ClippyApplet(48, config=Config())
        applet._clips = [Clip(text="a"), Clip(text="b")]
        applet._cur_position = 2
        applet._clipboard = MagicMock()

        applet.on_clicked()

        applet._clipboard.set_text.assert_called_once_with("b", -1)
        applet._clipboard.store.assert_called_once()

    def test_start_connects_clipboard_and_stop_disconnects(self, monkeypatch):
        applet = ClippyApplet(48, config=Config())
        clipboard = MagicMock()
        clipboard.connect.return_value = 99
        monkeypatch.setattr(
            clippy_mod.Gtk.Clipboard, "get", lambda *_a, **_k: clipboard
        )

        monkeypatch.setattr(clippy_mod.Gdk.Display, "get_default", lambda: None)
        applet.start(lambda: None)
        assert applet._clipboard is clipboard
        assert applet._selections[0].handler_id == 99

        applet.stop()
        clipboard.disconnect.assert_called_once_with(99)
        assert applet._clipboard is None
        assert applet._selections == []

    def test_copy_to_clipboard_helper_uses_clipboard(self):
        applet = ClippyApplet(48, config=Config())
        applet._clipboard = MagicMock()

        applet._copy_to_clipboard(Clip(text="hello"))

        applet._clipboard.set_text.assert_called_once_with("hello", -1)
        applet._clipboard.store.assert_called_once()


class TestClipStack:
    def test_empty_history_does_not_offer_a_stack(self):
        applet = ClippyApplet(48, config=Config())
        assert applet.stack_content(48) is None

    def test_stack_contains_the_full_history_newest_first(self):
        applet = ClippyApplet(48, config=Config())
        for index in range(15):
            applet.add_clip(f"Clipboard fixture {index}")
        content = applet.stack_content(48)
        assert [entry.label for entry in content.entries] == [
            f"Clipboard fixture {index}" for index in reversed(range(15))
        ]
        assert content.entry_limit is None
        assert content.label_max_width == 320
        assert all("Clipboard fixture" not in entry.key for entry in content.entries)

    def test_equal_labels_keep_distinct_stable_actions_and_ignore_evicted_clips(self):
        applet = ClippyApplet(48, config=Config())
        first, second = "same prefix " * 6 + "first", "same prefix " * 6 + "second"
        applet.add_clip(first)
        applet.add_clip(second)
        clipboard = applet._clipboard = MagicMock()
        content = applet.stack_content(48)
        assert content.entries[0].label == content.entries[1].label
        assert content.entries[0].key != content.entries[1].key
        content.entries[1].activate()
        clipboard.set_text.assert_called_once_with(first, -1)
        applet.add_clip(first)
        assert applet.stack_content(48).entries[0].key == content.entries[1].key
        applet._set_max_entries(1)
        clipboard.reset_mock()
        content.entries[0].activate()
        clipboard.set_text.assert_not_called()

    def test_previews_are_cached_at_menu_and_current_stack_sizes(self):
        applet = ClippyApplet(48, config=Config())
        applet.add_clip("#f00")
        first = applet.stack_content(48).entries[0]
        assert first.icon.get_width() == 48
        assert applet.stack_content(48).entries[0].icon is first.icon
        applet._preview(applet._clips[0], 24)
        assert {size for _, size in applet._previews} == {24, 48}
        applet.stack_content(96)
        assert {size for _, size in applet._previews} == {24, 96}
        applet._clear()
        assert applet._previews == {}

    def test_matching_filenames_keep_their_original_paths_when_copied(self):
        applet = ClippyApplet(48, config=Config())
        first, second = "file:///folder-a/report.txt", "file:///folder-b/report.txt"
        applet.add_clip(first)
        applet.add_clip(second)
        applet._clipboard = MagicMock()
        content = applet.stack_content(48)
        assert [entry.label for entry in content.entries] == [
            "report.txt",
            "report.txt",
        ]
        assert content.entries[0].key != content.entries[1].key
        content.entries[1].activate()
        applet._clipboard.set_text.assert_called_once_with(first, -1)


@pytest.mark.parametrize(
    "text,label",
    [
        ("file:///tmp/Folder/report%20final.pdf", "report final.pdf"),
        ("FILE:///C:/Folder/report.txt", "report.txt"),
        ("file://server/share/report.txt", "report.txt"),
        ("/tmp/Folder/report.pdf", "report.pdf"),
        ('"/tmp/Folder/report final.pdf"', "report final.pdf"),
        (r"C:\Folder\report.pdf", "report.pdf"),
        (r'"C:\Folder\report final.pdf"', "report final.pdf"),
        (r"\\server\share\report.pdf", "report.pdf"),
        ("file:///tmp/r%C3%A9sum%C3%A9.pdf", "résumé.pdf"),
        ("file:///tmp/first.txt\nfile:///tmp/second.pdf", "first.txt, second.pdf"),
        ("/tmp/Folder/", "Folder"),
        ("/", "/"),
        ("file:///", "file:///"),
        ("file://[broken/report.txt", "file://[broken/report.txt"),
        ("file:///tmp/invalid%00.txt", "file:///tmp/invalid%00.txt"),
        ("https://example.com/report.txt", "https://example.com/report.txt"),
        ("ordinary clipboard text", "ordinary clipboard text"),
        ("/tmp/report.txt\nordinary text", "/tmp/report.txt ordinary text"),
    ],
)
def test_file_labels_show_only_names_and_other_text_keeps_its_preview(text, label):
    assert Clip(text=text).label == label


class TestImagesAndColors:
    def test_row_padding_does_not_affect_image_identity(self):
        padded = Clip.from_image(
            pixels=b"abcXdef", width=1, height=2, rowstride=4, alpha=False
        )
        packed = Clip.from_image(
            pixels=b"abcdef", width=1, height=2, rowstride=3, alpha=False
        )
        assert padded == packed
        assert padded.pixels == b"abcdef"
        assert add_clip([padded], packed, 15) == ([packed], 1)

    def test_equal_pixels_with_different_geometry_remain_distinct(self):
        wide = Clip.from_image(
            pixels=b"abcdef", width=2, height=1, rowstride=6, alpha=False
        )
        tall = Clip.from_image(
            pixels=b"abcdef", width=1, height=2, rowstride=3, alpha=False
        )
        assert add_clip([wide], tall, 15) == ([wide, tall], 2)

    def test_cumulative_image_memory_evicts_oldest_entries(self, monkeypatch):
        from docking.applets.clippy import state

        first = Clip.from_image(
            pixels=b"abc", width=1, height=1, rowstride=3, alpha=False
        )
        second = Clip.from_image(
            pixels=b"def", width=1, height=1, rowstride=3, alpha=False
        )
        monkeypatch.setattr(state, "MAX_IMAGE_BYTES", 4)
        assert trim_clips([first, Clip(text="keep text"), second], 15) == [
            Clip(text="keep text"),
            second,
        ]

    @pytest.mark.parametrize(
        "changes",
        [
            {"width": 0},
            {"height": 0},
            {"height": 32769},
            {"rowstride": 1},
            {"pixels": b"ab"},
        ],
    )
    def test_invalid_image_data_is_rejected(self, changes):
        data = {
            "pixels": b"abc",
            "width": 1,
            "height": 1,
            "rowstride": 3,
            "alpha": False,
        }
        data.update(changes)
        with pytest.raises(ValueError, match="Invalid clipboard image"):
            Clip.from_image(**data)

    @pytest.mark.parametrize("color", ["#f00", "#f00f", "#ff0000", " #FF0000FF "])
    def test_hex_color_lengths_and_whitespace(self, color):
        assert parse_hex_color(color) == (1, 0, 0, 1)

    @pytest.mark.parametrize(
        "color", ["red", "#12345", "#1234567", "#ggg", "x#fff", "#fff\ntext"]
    )
    def test_invalid_hex_color_is_not_a_swatch(self, color):
        assert parse_hex_color(color) is None

    def test_alpha_is_preserved(self):
        assert parse_hex_color("#f008") == (1, 0, 0, 136 / 255)

    @pytest.mark.parametrize(
        "width,height,expected", [(1, 500, (1, 24)), (500, 1, (24, 1))]
    )
    def test_thumbnails_keep_nonzero_dimensions(self, width, height, expected):
        from docking.applets.clippy.render import clip_preview

        clip = Clip.from_image(
            pixels=b"a" * (width * height * 3),
            width=width,
            height=height,
            rowstride=width * 3,
            alpha=False,
        )
        preview = clip_preview(clip)
        assert preview is not None
        assert (preview.get_width(), preview.get_height()) == expected

    def test_swatches_render_without_a_display(self):
        from docking.applets.clippy.render import clip_preview

        preview = clip_preview(Clip(text="#ff0000"))
        assert preview is not None
        pixels = preview.get_pixels()
        center = 12 * preview.get_rowstride() + 12 * preview.get_n_channels()
        assert pixels[center : center + 3] == b"\xff\x00\x00"
