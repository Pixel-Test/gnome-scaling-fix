# SPDX-License-Identifier: GPL-2.0-or-later
"""The main window."""

from datetime import datetime
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk, Pango

import system
import updates
import x11_scale
from display_card import DisplayCard
from system import Snapshot, State
from translations import _
from worker import Worker

LOG_FILE = Path(GLib.get_user_state_dir(), "mutter-fractional-fix", "last.log")

PROGRESS_TEXT = {
    "download": "Downloading the source code…",
    "dependencies": "Installing build tools temporarily…",
    "build": "Building… {percent} %",
    "test": "Testing before installing…",
    "install": "Installing the fix…",
    "remove": "Restoring the original…",
    "cleanup": "Cleaning up…",
}

ERROR_TEXT = {
    "patch": "The fix doesn't fit your new Mutter version yet. It needs to be "
             "adapted first. Nothing was changed.",
    "packaging": "The source package for your Mutter version wasn't found. It "
                 "may be too new or modified. Nothing was changed.",
    "download": "The source code couldn't be downloaded. Check your internet "
                "connection and try again. Nothing was changed.",
    "password": "No valid password was entered. Nothing was installed or "
                "removed.",
    "busy": "Another installation or update is running. Wait until it's done "
            "and try again.",
    "tools": "A required program is missing. The error output shows which one.",
    "atomic": "Image-based systems such as Silverblue and Bazzite aren't "
              "supported. Nothing was changed.",
    "unsupported": "This distribution isn't supported. Nothing was changed.",
    "dependencies": "The build tools couldn't be installed. Updating your "
                    "system first often helps.",
    "build": "Mutter couldn't be built. Nothing was installed.",
    "test": "The new Mutter didn't pass the test, so it wasn't installed. "
            "Your system is unchanged.",
    "install": "The finished package couldn't be installed.",
    "remove": "The original Mutter couldn't be restored. Check your internet "
              "connection and try again.",
}


class Window(Adw.ApplicationWindow):
    def __init__(self, application=None, read_snapshot=system.read_snapshot,
                 worker_class=Worker, scale_service=x11_scale, log_file=LOG_FILE,
                 app_updates=updates):
        super().__init__(application=application, title=_("Scaling Fix"),
                         default_width=560, default_height=760,
                         width_request=360, height_request=400)
        self._read_snapshot = read_snapshot
        self._worker_class = worker_class
        self._scale_service = scale_service
        self._worker = None
        self._log_file = log_file
        self._app_updates = app_updates

        self._stack = Gtk.Stack(
            transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self._stack.add_named(self._build_overview(), "overview")
        self._stack.add_named(self._build_progress(), "progress")

        self._toasts = Adw.ToastOverlay(child=self._stack)
        self._restart_banner = Adw.Banner(
            title=_("A new version of this app was installed"),
            button_label=_("Restart"))
        self._restart_banner.connect("button-clicked", self._on_restart_clicked)

        view = Adw.ToolbarView(content=self._toasts)
        view.add_top_bar(self._build_header())
        view.add_top_bar(self._restart_banner)
        self.set_content(view)

        self._add_action("refresh", self.refresh)
        self._add_action("show-log", self._show_log)
        self._add_action("update-app", self._update_app)
        self.connect("close-request", self._on_close_request)
        self.refresh()

    ### Layout ###

    def _add_action(self, name: str, callback) -> None:
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", lambda *_args: callback())
        self.add_action(action)

    def _build_header(self) -> Adw.HeaderBar:
        menu = Gio.Menu()
        menu.append(_("Refresh"), "win.refresh")
        menu.append(_("Show Log"), "win.show-log")
        menu.append(_("Check for App Updates"), "win.update-app")
        section = Gio.Menu()
        section.append(_("Uninstall This App…"), "app.uninstall")
        section.append(_("About"), "app.about")
        menu.append_section(None, section)

        header = Adw.HeaderBar()
        header.pack_end(Gtk.MenuButton(
            icon_name="open-menu-symbolic", menu_model=menu, primary=True,
            tooltip_text=_("Main Menu")))
        return header

    def _build_overview(self) -> Gtk.Widget:
        self._icon = Gtk.Image(pixel_size=72)
        self._title = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER)
        self._title.add_css_class("title-1")
        self._description = Gtk.Label(
            wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=48)
        self._button = Gtk.Button(halign=Gtk.Align.CENTER, margin_top=12)
        self._button.connect("clicked", lambda _button: self._button_action())

        self._second_button = Gtk.Button(
            label=_("Stop Using the Fix"), halign=Gtk.Align.CENTER,
            css_classes=["pill", "flat"])
        self._second_button.connect("clicked", lambda _button: self._ask_remove())

        self._displays = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=24, margin_top=24)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_top=24, margin_bottom=24, margin_start=12,
                      margin_end=12)
        for widget in (self._icon, self._title, self._description,
                       self._button, self._second_button, self._displays):
            box.append(widget)
        return Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            child=Adw.Clamp(maximum_size=520, child=box))

    def _build_progress(self) -> Gtk.Widget:
        self._progress_bar = Gtk.ProgressBar()
        self._progress_label = Gtk.Label(wrap=True)
        self._progress_label.add_css_class("dimmed")
        self._cancel_button = Gtk.Button(
            label=_("Cancel"), halign=Gtk.Align.CENTER, margin_top=12)
        self._cancel_button.add_css_class("pill")
        self._cancel_button.connect("clicked", self._on_cancel_clicked)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for widget in (self._progress_bar, self._progress_label,
                       self._cancel_button):
            box.append(widget)
        self._progress_page = Adw.StatusPage(
            icon_name="system-run-symbolic",
            child=Adw.Clamp(maximum_size=360, child=box))
        return self._progress_page

    @property
    def is_busy(self) -> bool:
        return self._worker is not None

    ### Overview ###

    def refresh(self) -> None:
        if self._worker:
            return
        self._restart_banner.set_revealed(self._app_updates.is_restart_needed())
        snapshot = self._read_snapshot()
        self._show_state(snapshot)

        while child := self._displays.get_first_child():
            self._displays.remove(child)
        for display in snapshot.displays:
            self._displays.append(DisplayCard(display))
        if not snapshot.displays:
            label = Gtk.Label(label=_("No display information available"))
            label.add_css_class("dimmed")
            self._displays.append(label)
        if snapshot.state is not State.UNSUPPORTED:
            self._displays.append(self._build_options())
        self._stack.set_visible_child_name("overview")

    def _build_options(self) -> Gtk.Widget:
        group = Adw.PreferencesGroup()
        if self._scale_service.is_available():
            group.add(self._build_scale_row())
        row = Adw.SwitchRow(
            title=_("Update This App Automatically"),
            subtitle=_("Gets new versions from GitHub. The fix itself is only "
                       "changed when you confirm it."),
            active=self._app_updates.is_automatic())
        row.connect("notify::active", lambda row, _property:
                    self._app_updates.set_automatic(row.get_active()))
        group.add(row)
        return group

    def _build_scale_row(self) -> Gtk.Widget:
        row = Adw.SwitchRow(
            title=_("Correct the Size of X11 Apps"),
            subtitle=_("For Steam and others that look too small. Restart them "
                       "after changing this."),
            active=self._scale_service.is_enabled())
        row.connect("notify::active", self._on_scale_switched)
        return row

    def _on_scale_switched(self, row, _property) -> None:
        if row.get_active():
            self._scale_service.enable()
        else:
            self._scale_service.disable()

    def _update_app(self) -> None:
        def on_finished(success: bool) -> None:
            self.refresh()
            if not success:
                text = _("Couldn't get updates, try again later")
            elif self._app_updates.is_restart_needed():
                return  # the banner says it
            else:
                text = _("You have the newest version")
            self._toasts.add_toast(Adw.Toast(title=text))

        self._app_updates.update(on_finished)

    def _on_restart_clicked(self, _banner) -> None:
        if not self.is_busy:
            self._app_updates.restart()
            self.close()

    def _show_state(self, snapshot: Snapshot) -> None:
        self._second_button.set_visible(snapshot.state is State.REPLACED)
        affected = any(not display.is_exact for display in snapshot.displays)
        match snapshot.state:
            case State.NOT_INSTALLED if affected or not snapshot.displays:
                self._set_overview(
                    "dialog-warning-symbolic", "warning",
                    _("Games Render Too Many Pixels"),
                    _("GNOME makes games and other X11 apps render in a higher "
                      "resolution than your display has. The fix makes them "
                      "use the real one."),
                    _("Install Fix"), "suggested-action", self._ask_install)
            case State.NOT_INSTALLED:
                self._set_overview(
                    "object-select-symbolic", "success",
                    _("No Fix Needed Right Now"),
                    _("Your current scale isn't affected. Scales such as 125 % "
                      "or 150 % are."),
                    _("Install Anyway"), None, self._ask_install)
            case State.INSTALLED:
                self._set_overview(
                    "object-select-symbolic", "success", _("The Fix Is Active"),
                    _("Games see the real resolution of your display."),
                    _("Remove Fix"), None, self._ask_remove)
            case State.OUTDATED:
                self._set_overview(
                    "software-update-available-symbolic", "accent",
                    _("Update Available"),
                    _("A newer version of the fix is ready. It also makes X11 "
                      "apps sharp."),
                    _("Update Fix"), "suggested-action", self._ask_install)
            case State.UPDATED:
                self._set_overview(
                    "object-select-symbolic", "success", _("The Fix Is Active"),
                    _("Games see the real resolution of your display. The "
                      "newest version of the fix is used the next time you "
                      "log in."),
                    _("Remove Fix"), None, self._ask_remove)
            case State.REPLACED:
                self._set_overview(
                    "software-update-available-symbolic", "accent",
                    _("Mutter Was Updated"),
                    _("The update replaced the fix. Add it to the new version "
                      "with one click."),
                    _("Add Fix Again"), "suggested-action", self._ask_install)
            case State.LOGOUT_TO_ACTIVATE:
                self._set_overview(
                    "system-log-out-symbolic", "accent", _("Almost Done"),
                    _("The fix is installed. Log out and back in to activate "
                      "it."),
                    _("Log Out…"), "suggested-action", system.log_out)
            case State.LOGOUT_TO_DEACTIVATE:
                self._set_overview(
                    "system-log-out-symbolic", "accent", _("Almost Done"),
                    _("The fix is removed. Log out and back in to finish."),
                    _("Log Out…"), "suggested-action", system.log_out)
            case State.UNSUPPORTED:
                self._set_overview(
                    "dialog-error-symbolic", "error", _("Not Supported"),
                    _("This app needs GNOME on Wayland and Fedora or an "
                      "Arch-based distribution. Image-based systems such as "
                      "Silverblue aren't supported."))

    def _set_overview(self, icon, icon_style, title, description,
                      button=None, button_style=None, action=None) -> None:
        self._icon.set_from_icon_name(icon)
        self._icon.set_css_classes([icon_style])
        self._title.set_label(title)
        self._description.set_label(description)
        self._button.set_visible(button is not None)
        self._button.set_label(button or "")
        self._button.set_css_classes(
            ["pill"] + ([button_style] if button_style else []))
        self._button_action = action

    ### Dialogs ###

    def _ask(self, heading: str, body: str, confirm: str,
             appearance: Adw.ResponseAppearance, action) -> None:
        dialog = Adw.AlertDialog(heading=heading, body=body,
                                 default_response="confirm",
                                 close_response="cancel")
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("confirm", confirm)
        dialog.set_response_appearance("confirm", appearance)
        dialog.connect("response::confirm", lambda *_args: action())
        dialog.present(self)

    def _ask_install(self) -> None:
        self._ask(
            _("Install the Fix?"),
            _("This rebuilds Mutter, the part of GNOME that manages windows, "
              "with a small correction. It takes a few minutes and is tested "
              "before it's installed.\n\nA Mutter update replaces the fix, then you "
              "can install it again here."),
            _("Install"), Adw.ResponseAppearance.SUGGESTED,
            lambda: self._run("install"))

    def _ask_remove(self) -> None:
        self._ask(
            _("Remove the Fix?"),
            _("This restores the original Mutter package of your "
              "distribution."),
            _("Remove"), Adw.ResponseAppearance.DESTRUCTIVE,
            lambda: self._run("remove"))

    def _show_log(self) -> None:
        text = ("\n".join(self._worker.log) if self._worker
                else self._read_log()) or _("Nothing has been run yet.")
        view = Gtk.TextView(editable=False, monospace=True, cursor_visible=False,
                            wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=12,
                            right_margin=12, top_margin=12, bottom_margin=12)
        view.get_buffer().set_text(text)
        copy = Gtk.Button(icon_name="edit-copy-symbolic",
                          tooltip_text=_("Copy"))
        copy.connect("clicked", lambda _button: self.get_clipboard().set(text))
        header = Adw.HeaderBar()
        header.pack_start(copy)
        toolbar = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=view))
        toolbar.add_top_bar(header)
        dialog = Adw.Dialog(title=_("Log"), child=toolbar, content_width=640,
                            content_height=560)
        dialog.present(self)
        # What went wrong is at the end
        GLib.idle_add(lambda: view.scroll_to_iter(
            view.get_buffer().get_end_iter(), 0, False, 0, 0) and False)

    ### Installing and removing ###

    def _run(self, command: str) -> None:
        installing = command == "install"
        self._progress_page.set_title(
            _("Installing") if installing else _("Removing"))
        self._progress_page.set_description(
            _("You can keep using your computer. Your password is needed "
              "twice.") if installing else _("Your password is needed once."))
        self._worker = self._worker_class(
            command, self._on_progress,
            lambda success, cancelled:
                self._on_finished(command, success, cancelled))
        self._on_progress("download" if installing else "remove", 0.0)
        self._stack.set_visible_child_name("progress")

    def _on_progress(self, stage: str, fraction: float) -> None:
        self._progress_bar.set_fraction(fraction)
        self._progress_label.set_label(
            _(PROGRESS_TEXT.get(stage, "Installing")).format(
                percent=round(fraction * 100)))
        self._cancel_button.set_sensitive(self._worker.can_cancel)

    def _on_cancel_clicked(self, _button) -> None:
        self._worker.cancel()
        self._cancel_button.set_sensitive(False)

    def _on_finished(self, command: str, success: bool,
                     cancelled: bool) -> None:
        worker = self._worker
        self._save_log(command, worker.log)
        self._worker = None
        self.refresh()
        if success or cancelled:
            return
        dialog = Adw.AlertDialog(
            heading=_("Installation Failed") if command == "install"
            else _("Removal Failed"),
            body=_(ERROR_TEXT.get(worker.error,
                                  "The log shows what went wrong.")))
        if worker.error_output:
            dialog.set_extra_child(self._build_error_output(worker.error_output))
        dialog.add_response("close", _("Close"))
        dialog.add_response("log", _("Show Log"))
        dialog.connect("response::log", lambda *_args: self._show_log())
        dialog.present(self)

    def _save_log(self, command: str, log: list[str]) -> None:
        """Keeps the log of the last run, also after closing the app."""
        try:
            self._log_file.parent.mkdir(parents=True, exist_ok=True)
            self._log_file.write_text("\n".join(
                [f"{datetime.now():%Y-%m-%d %H:%M} {command}", *log, ""]),
                encoding="utf-8")
        except OSError as error:
            print(f"Cannot save the log: {error}")

    def _read_log(self) -> str:
        try:
            return self._log_file.read_text(encoding="utf-8")
        except OSError:
            return ""

    @staticmethod
    def _build_error_output(lines: list[str]) -> Gtk.Widget:
        label = Gtk.Label(label="\n".join(lines), xalign=0,
                          wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR,
                          css_classes=["monospace", "caption"],
                          margin_top=12, margin_bottom=12, margin_start=12,
                          margin_end=12)
        return Gtk.ScrolledWindow(
            child=label, css_classes=["card"], max_content_height=200,
            propagate_natural_height=True,
            hscrollbar_policy=Gtk.PolicyType.NEVER)

    def _on_close_request(self, _window) -> bool:
        # Stay open until the work is done, or it couldn't report problems
        return self._worker is not None
