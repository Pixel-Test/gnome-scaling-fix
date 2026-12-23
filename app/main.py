#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Graphical app for mutter-fractional-fix."""

import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
# pylint: disable=wrong-import-position
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

import system
import updates
from system import State
from translations import _
from window import Window

APP_ID = "io.github.MutterFractionalFix"
PACMAN_LOCK = Path("/var/lib/pacman/db.lck")
ROOT = Path(__file__).resolve().parent.parent

CSS = """
.on-screen {
  color: var(--accent-fg-color);
  font-size: 1.25em;
  font-weight: 800;
}
"""


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self._window = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        GLib.set_application_name(_("Scaling Fix"))
        Gtk.Window.set_default_icon_name(APP_ID)
        load_css()
        for name, callback in (("about", self._show_about),
                               ("uninstall", self._ask_uninstall),
                               ("check-update", self._check_update)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_args, call=callback: call())
            self.add_action(action)

    def do_activate(self):
        if not self._window:
            self._window = Window(self)
            self._window.connect("notify::is-active", self._on_focus)
        self._window.present()

    def _on_focus(self, window, _property):
        # The scale may have been changed in the meantime
        if window.is_active():
            window.refresh()

    def _check_update(self, seconds_left=600):
        """Called by a systemd unit at login and when Mutter was updated."""
        if PACMAN_LOCK.exists() and seconds_left > 0:
            self.hold()
            GLib.timeout_add_seconds(2, self._continue_check, seconds_left - 2)
            return
        if self._window and self._window.is_busy:
            return
        state = system.read_state()
        if state is State.REPLACED:
            notification = Gio.Notification.new(_("Mutter Was Updated"))
            notification.set_body(_("The update replaced the scaling fix. Click "
                                    "here to add it again."))
        elif state is State.OUTDATED:
            notification = Gio.Notification.new(_("Update Available"))
            notification.set_body(_("There is a newer version of the scaling "
                                    "fix. Click here to install it."))
        else:
            self.withdraw_notification("update")
            return
        self.send_notification("update", notification)

    def _continue_check(self, seconds_left):
        self._check_update(seconds_left)
        self.release()
        return GLib.SOURCE_REMOVE

    def _show_about(self):
        Adw.AboutDialog(
            application_name=_("Scaling Fix"), application_icon=APP_ID,
            version=updates.RUNNING_VERSION,
            website="https://github.com/Pixel-Test/mutter-fractional-fix", license_type=Gtk.License.GPL_2_0,
            comments=_("Unofficial fix for fractional scaling of X11 apps in "
                       "GNOME")).present(self._window)

    def _ask_uninstall(self):
        installed = system.is_provided(system.MARKER)
        dialog = Adw.AlertDialog(
            heading=_("Uninstall This App?"),
            body=_("This only removes the app. The fix itself stays installed, "
                   "remove it first if you no longer want it.") if installed
            else _("This removes the app and its launcher."),
            close_response="cancel")
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("confirm", _("Uninstall"))
        dialog.set_response_appearance(
            "confirm", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response::confirm", lambda *_args: self._uninstall())
        dialog.present(self._window)

    def _uninstall(self):
        subprocess.run([str(ROOT / "app-setup"), "uninstall"], check=False)
        self.quit()


def load_css():
    provider = Gtk.CssProvider()
    provider.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


if __name__ == "__main__":
    sys.exit(Application().run(sys.argv))
