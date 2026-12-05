"""RSS subscription prompts and their asynchronous work."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gtk, Pango

from docking.applets.popup import add_cancel_ok_buttons, prepare_dialog_content
from docking.applets.rss.api import ImportPreview, inspect_url, read_opml, refresh_feed
from docking.applets.rss.state import Feed, FeedUpdate, feed_title
from docking.applets.worker import BackgroundWorker
from docking.i18n import _


class SubscriptionDialogs:
    def __init__(
        self,
        *,
        worker: BackgroundWorker,
        existing: Callable[[], set[str]],
        add: Callable[[Iterable[Feed], FeedUpdate | None], str],
    ) -> None:
        self._worker = worker
        self._existing = existing
        self._add = add
        self._dialog: Gtk.Dialog | None = None
        self._chooser: Gtk.FileChooserNative | None = None

    def close(self) -> None:
        if self._chooser is not None:
            chooser, self._chooser = self._chooser, None
            chooser.destroy()
        if self._dialog is not None:
            self._dialog.destroy()

    def show_add(self, parent: Gtk.Window) -> None:
        self.close()
        dialog, box = self._create_dialog(parent, _("Add RSS Subscription"), _("Add"))
        label = Gtk.Label(label=_("Feed or website URL"), xalign=0)
        entry = Gtk.Entry(placeholder_text="https://", activates_default=True)
        entry.get_accessible().set_name(label.get_text())
        box.pack_start(label, False, False, 0)
        box.pack_start(entry, False, False, 0)
        choices = Gtk.ComboBoxText()
        for cell in choices.get_cells():
            cell.set_property("ellipsize", Pango.EllipsizeMode.END)
        choices.get_accessible().set_name(_("Discovered feeds"))
        choices.set_no_show_all(True)
        box.pack_start(choices, False, False, 0)
        status = Gtk.Label(xalign=0, wrap=True)
        box.pack_start(status, False, False, 0)
        candidates: tuple[Feed, ...] = ()

        def entry_changed(_entry: Gtk.Entry) -> None:
            nonlocal candidates
            candidates = ()
            choices.hide()
            status.set_text("")

        def working(active: bool) -> None:
            entry.set_sensitive(not active)
            choices.set_sensitive(not active)
            dialog.set_response_sensitive(Gtk.ResponseType.OK, not active)

        def finished(result: FeedUpdate | tuple[Feed, ...]) -> None:
            nonlocal candidates
            if self._dialog is not dialog:
                return
            working(False)
            if isinstance(result, FeedUpdate):
                feed = Feed(result.url, result.title or feed_title(result.url))
                error = self._add((feed,), result)
                if error:
                    status.set_text(error)
                else:
                    dialog.destroy()
                return
            candidates = result
            if not candidates:
                status.set_text(
                    _("This website did not advertise an RSS or Atom feed.")
                )
                return
            choices.remove_all()
            for candidate in candidates:
                choices.append_text(f"{candidate.title} — {candidate.url}")
            choices.set_active(0)
            choices.show()
            choices.grab_focus()
            status.set_text(_("Choose a feed to add."))

        def failed(exc: Exception) -> None:
            if self._dialog is dialog:
                working(False)
                status.set_text(
                    str(exc)
                    if isinstance(exc, ValueError)
                    else _("Could not load this URL.")
                )

        def response(_dialog: Gtk.Dialog, code: int) -> None:
            if code != Gtk.ResponseType.OK:
                dialog.destroy()
                return
            if not entry.get_sensitive():
                return
            url = entry.get_text()
            index = choices.get_active()
            candidate = candidates[index] if 0 <= index < len(candidates) else None
            working(True)
            status.set_text(_("Checking URL..."))
            self._worker.run(
                name="discover-feed",
                fn=lambda: refresh_feed(candidate) if candidate else inspect_url(url),
                on_result=finished,
                on_error=failed,
            )

        entry.connect("changed", entry_changed)
        dialog.connect("response", response)
        dialog.show_all()
        entry.grab_focus()

    def show_import(self, parent: Gtk.Window) -> None:
        self.close()
        chooser = Gtk.FileChooserNative(
            title=_("Choose OPML File"),
            transient_for=parent,
            action=Gtk.FileChooserAction.OPEN,
            accept_label=_("Open"),
            cancel_label=_("Cancel"),
        )
        chooser.set_modal(True)
        chooser.set_local_only(True)
        self._chooser = chooser

        def response(_chooser: Gtk.FileChooserNative, code: int) -> None:
            if self._chooser is not chooser:
                return
            filename = (
                chooser.get_filename() if code == Gtk.ResponseType.ACCEPT else None
            )
            self._chooser = None
            chooser.destroy()
            if filename:
                self._preview_import(parent, Path(filename))

        chooser.connect("response", response)
        chooser.show()

    def _preview_import(self, parent: Gtk.Window, path: Path) -> None:
        dialog, box = self._create_dialog(parent, _("Import OPML"), _("Import"))
        status = Gtk.Label(label=_("Reading subscriptions..."), xalign=0, wrap=True)
        box.pack_start(status, False, False, 0)
        preview = Gtk.TextView(editable=False, cursor_visible=False)
        preview.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        preview.get_accessible().set_name(_("Subscriptions to import"))
        scroll = Gtk.ScrolledWindow()
        scroll.set_min_content_height(160)
        scroll.add(preview)
        box.pack_start(scroll, True, True, 0)
        dialog.set_response_sensitive(Gtk.ResponseType.OK, False)
        feeds: tuple[Feed, ...] = ()

        def finished(result: ImportPreview) -> None:
            nonlocal feeds
            if self._dialog is not dialog:
                return
            feeds = result.feeds
            status.set_text(
                _(
                    "Ready to import: {ready}. Skipped: {invalid} invalid, "
                    "{duplicates} duplicate, {over_limit} over the feed limit."
                ).format(
                    ready=len(feeds),
                    invalid=result.invalid,
                    duplicates=result.duplicates,
                    over_limit=result.over_limit,
                )
            )
            buffer = preview.get_buffer()
            if buffer is not None:
                buffer.set_text(
                    "\n\n".join(f"{feed.title}\n{feed.url}" for feed in feeds)
                )
            dialog.set_response_sensitive(Gtk.ResponseType.OK, bool(feeds))

        def failed(exc: Exception) -> None:
            if self._dialog is dialog:
                status.set_text(
                    str(exc)
                    if isinstance(exc, ValueError)
                    else _("Could not read the OPML file.")
                )

        def response(_dialog: Gtk.Dialog, code: int) -> None:
            if code == Gtk.ResponseType.OK:
                if not feeds:
                    return
                if error := self._add(feeds, None):
                    status.set_text(error)
                    return
            dialog.destroy()

        dialog.connect("response", response)
        dialog.show_all()
        existing = self._existing()
        self._worker.run(
            name="read-opml",
            fn=lambda: read_opml(path, existing=existing),
            on_result=finished,
            on_error=failed,
        )

    def _create_dialog(
        self, parent: Gtk.Window, title: str, action: str
    ) -> tuple[Gtk.Dialog, Gtk.Box]:
        dialog = Gtk.Dialog(
            title=title, transient_for=parent, modal=True, destroy_with_parent=True
        )
        add_cancel_ok_buttons(dialog=dialog, ok_label=action)
        box = prepare_dialog_content(
            dialog=dialog, width=480, default_response=Gtk.ResponseType.OK
        )
        self._dialog = dialog
        dialog.connect("destroy", self._dialog_closed)
        return dialog, box

    def _dialog_closed(self, dialog: Gtk.Dialog) -> None:
        if self._dialog is dialog:
            self._dialog = None
