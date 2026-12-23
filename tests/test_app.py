#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests the app without touching the system. Needs a display, see README.

With SCREENSHOTS=DIR, also saves a picture of each state there.
"""

import ast
import os
import re
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gio, Gtk

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import main
import system
import translations
import window as window_module
import x11_scale
from system import Display, Snapshot, State
from window import Window
from worker import Worker

WRONG = Display("DP-3", 'LG Electronics 32"', 3840, 2160, 59.997, 4 / 3, 5760, 3240)
RIGHT = Display("DP-3", 'LG Electronics 32"', 3840, 2160, 59.997, 4 / 3, 3840, 2160)
SECOND = Display("HDMI-1", 'Dell 27"', 2560, 1440, 144, 1, 3413, 1920)
SCREENSHOTS = os.environ.get("SCREENSHOTS")


def iterate(seconds, until=lambda: False):
    context = GLib.MainContext.default()
    done = []
    GLib.timeout_add(int(seconds * 1000), lambda: done.append(1) and False)
    while not done and not until():
        context.iteration(True)


def screenshot(window, name):
    if not SCREENSHOTS:
        return
    iterate(0.6)
    paintable = Gtk.WidgetPaintable.new(window)
    node = None
    while node is None:  # nothing to paint while the window is being redrawn
        iterate(0.05)
        snapshot = Gtk.Snapshot()
        paintable.snapshot(snapshot, window.get_width(), window.get_height())
        node = snapshot.to_node()
    texture = window.get_renderer().render_texture(node, None)
    texture.save_to_png(os.path.join(SCREENSHOTS, f"{name}.png"))


def mutter_state(scales, transform=0, width=3840, height=2160):
    monitors, logical = [], []
    for index, scale in enumerate(scales):
        spec = (f"DP-{index}", "ACME", "Screen", "1")
        monitors.append((spec, [
            ("other", 800, 600, 60.0, 1.0, [1.0], {}),
            ("current", width, height, 60.0, 1.0, [1.0], {"is-current": True}),
        ], {"display-name": f"Screen {index}"}))
        logical.append((0, 0, scale, transform, index == 0, [spec], {}))
    return (1, monitors, logical, {})


class DetectionTest(unittest.TestCase):
    def test_xrandr(self):
        output = ("Screen 0: current 5760 x 3240\n"
                  "DP-3 connected primary 5760x3240+0+0 (normal) 700mm x 400mm\n"
                  "   3840x2160     59.98 +\n"
                  "HDMI-1 connected 1920x1080+5760+0 (normal)\n"
                  "DP-4 disconnected (normal)\n")
        self.assertEqual(system.parse_xrandr(output),
                         {"DP-3": (5760, 3240), "HDMI-1": (1920, 1080)})

    def test_calculated_sizes(self):
        for scale, expected in ((1, 3840), (1.25, 6144), (4 / 3, 5760),
                                (1.5, 5120), (2, 3840)):
            with self.subTest(scale=scale):
                [before] = system.parse_displays(mutter_state([scale]), {}, False)
                [after] = system.parse_displays(mutter_state([scale]), {}, True)
                self.assertEqual(before.x11_width, expected)
                self.assertEqual(before.is_exact, expected == 3840)
                self.assertTrue(after.is_exact)

    def test_rotated(self):
        [display] = system.parse_displays(mutter_state([1.5], 1), {}, True)
        self.assertEqual((display.width, display.height), (2160, 3840))
        self.assertTrue(display.is_exact)

    def test_several_monitors(self):
        displays = system.parse_displays(mutter_state([1, 1.5]), {}, True)
        self.assertEqual([d.is_exact for d in displays], [False, True])

    def test_replaced_mutter(self):
        with tempfile.TemporaryDirectory() as directory:
            process = Path(directory, "42")
            process.mkdir()
            (process / "comm").write_text("gnome-shell\n")
            maps = "7f00-7f01 r-xp 0 00:1 1  /usr/lib/libmutter-51.so.0.0.0"
            (process / "maps").write_text(maps + "\n")
            self.assertFalse(system.is_mutter_replaced(Path(directory)))
            (process / "maps").write_text(maps + " (deleted)\n")
            self.assertTrue(system.is_mutter_replaced(Path(directory)))


class TranslationTest(unittest.TestCase):
    def test_everything_is_translated(self):
        texts = set(window_module.ERROR_TEXT.values()) | set(window_module.PROGRESS_TEXT.values())
        for file in ("window.py", "main.py", "display_card.py"):
            tree = ast.parse(Path(window_module.__file__).with_name(file).read_text())
            texts |= {node.args[0].value for node in ast.walk(tree)
                      if isinstance(node, ast.Call) and
                      getattr(node.func, "id", "") == "_" and
                      isinstance(node.args[0], ast.Constant)}
        self.assertGreater(len(texts), 40)
        self.assertEqual(texts - set(translations.GERMAN), set())

    def test_every_error_is_explained(self):
        script = Path(__file__).parent.parent / "mutter-fractional-fix"
        used = set(re.findall(r'(?:fail|fail_root \$\?) ([a-z]+) "',
                              script.read_text()))
        self.assertEqual(used, set(window_module.ERROR_TEXT))


class StateTest(unittest.TestCase):
    def read(self, provided, hook=False, replaced=False, displays=()):
        with tempfile.NamedTemporaryFile() as file, \
             mock.patch.dict(os.environ, XDG_SESSION_TYPE="wayland",
                             XDG_CURRENT_DESKTOP="GNOME"), \
             mock.patch.object(system, "is_provided", lambda dep: dep in provided), \
             mock.patch.object(system, "is_mutter_replaced", lambda: replaced), \
             mock.patch.object(system, "HOOK",
                               Path(file.name if hook else "/nonexistent")), \
             mock.patch.object(system, "read_displays", lambda _: list(displays)):
            return system.read_snapshot().state

    def test_states(self):
        old = [system.MARKER]
        new = [*old, f"{system.MARKER}>={system.REVISION}"]
        whole = replace(RIGHT, scale=2.0)
        for expected, arguments in (
                (State.NOT_INSTALLED, {"provided": []}),
                (State.INSTALLED, {"provided": new, "hook": True}),
                (State.OUTDATED, {"provided": old, "hook": True}),
                (State.REPLACED, {"provided": [], "hook": True}),
                (State.REPLACED, {"provided": [], "hook": True, "replaced": True}),
                (State.LOGOUT_TO_DEACTIVATE, {"provided": [], "replaced": True}),
                (State.LOGOUT_TO_ACTIVATE,
                 {"provided": new, "replaced": True, "displays": [WRONG]}),
                (State.LOGOUT_TO_ACTIVATE,
                 {"provided": new, "replaced": True, "displays": [whole]}),
                (State.LOGOUT_TO_ACTIVATE, {"provided": new, "replaced": True}),
                (State.UPDATED,
                 {"provided": new, "replaced": True, "displays": [RIGHT]})):
            with self.subTest(expected=expected, **arguments):
                self.assertEqual(self.read(**arguments), expected)


class RevisionTest(unittest.TestCase):
    def test_same_in_script(self):
        script = Path(__file__).parent.parent / "mutter-fractional-fix"
        self.assertIn(f"readonly REVISION={system.REVISION} ",
                      script.read_text())


class X11ScaleTest(unittest.TestCase):
    def test_exact_scale(self):
        for scale in (1, 1.25, 4 / 3, 1.5, 2):
            with self.subTest(scale=scale):
                width = x11_scale.layout_width(mutter_state([scale]))
                self.assertEqual(x11_scale.exact_scale(3840, width),
                                 round(scale, 3))
        self.assertEqual(x11_scale.layout_width(mutter_state([1.5], 1)), 1440)

    def test_resources(self):
        before = "Xft.dpi:\t96\nXft.rgba:\tnone\nXft.dpiX:\t1"
        after = x11_scale.update_resources(before, {"Xft.dpi": 128, "New": 3})
        self.assertEqual(
            after, "Xft.dpi:\t128\nXft.rgba:\tnone\nXft.dpiX:\t1\nNew:\t3\n")

    def test_overrides(self):
        self.assertEqual(x11_scale.make_overrides(2, 2, 1, 24), {})
        self.assertEqual(x11_scale.make_overrides(1.5, 2, 1, 24), {
            "Xft/DPI": 144 * 1024, "Gdk/UnscaledDPI": 72 * 1024,
            "Gtk/CursorThemeSize": 36})


class WorkerTest(unittest.TestCase):
    def run_script(self, body, cancel_at=None):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory, "script")
            script.write_text("#!/bin/bash\n" + body)
            script.chmod(0o755)
            progress, result = [], []

            def on_progress(stage, fraction):
                progress.append((stage, round(fraction, 3)))
                if stage == cancel_at:
                    worker.cancel()

            worker = Worker("install", on_progress,
                            lambda *args: result.append(args), script)
            iterate(3, until=lambda: result)
            self.assertTrue(result, "worker did not finish")
            return progress, result[0], worker.log

    def test_success(self):
        progress, result, log = self.run_script(
            'echo "@stage build"; echo "[50/100] x"; echo "@stage test"')
        self.assertEqual(progress, [("build", 0.1), ("build", 0.475), ("test", 0.85)])
        self.assertEqual(result, (True, False))
        self.assertEqual(log, ["[50/100] x"])

    def test_failure(self):
        _progress, result, log = self.run_script("echo oops >&2; exit 1")
        self.assertEqual(result, (False, False))
        self.assertEqual(log, ["oops"])

    def test_error_output(self):
        # What is printed while cleaning up doesn't hide the problem
        body = ('echo "@stage build"; for i in $(seq 30); do echo "line $i"; done;'
                'echo "error: bad" >&2; echo "@error build" >&2; echo cleanup; exit 1')
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory, "script")
            script.write_text("#!/bin/bash\n" + body)
            script.chmod(0o755)
            done = []
            worker = Worker("install", lambda *_: None,
                            lambda *args: done.append(args), script)
            iterate(3, until=lambda: done)
        self.assertEqual(worker.error, "build")
        self.assertEqual(worker.error_output[-2:], ["line 30", "error: bad"])
        self.assertEqual(len(worker.error_output), 15)

    def test_cancel_stops_children_and_cleans_up(self):
        _progress, result, log = self.run_script(
            "trap 'echo cleaned up' EXIT; trap 'exit 130' TERM\n"
            'echo "@stage build"; sleep 30; echo unreachable', cancel_at="build")
        self.assertEqual(result, (False, True))
        self.assertIn("cleaned up", log)
        self.assertNotIn("unreachable", log)

    def test_output_details(self):
        _progress, result, log = self.run_script(
            "echo; printf 'gr\\xfc\\xdfe\\nno newline'; "
            "head -c 9000 /dev/zero | tr '\\0' x; exit 0")
        self.assertEqual(result, (True, False))
        self.assertEqual(log[:2], ["", "gr\ufffd\ufffde"])
        self.assertEqual(log[2], "no newline" + 9000 * "x")

    def test_cannot_cancel_pacman(self):
        _progress, result, _log = self.run_script(
            'echo "@stage install"; sleep 0.3', cancel_at="install")
        self.assertEqual(result, (True, False))


class FakeWorker:
    log = ["[1/4005] Compiling", "error: something broke"]
    error = "patch"
    error_output = ["error: patch failed: src/wayland/meta-xwayland.c:1364",
                    "error: the fix doesn't fit Mutter 52.0-1 yet"]
    can_cancel = True

    def __init__(self, command, on_progress, on_finished):
        self.command = command
        self.on_progress = on_progress
        self.on_finished = on_finished


class FakeScaleService:
    def __init__(self):
        self.enabled = True

    def is_available(self):
        return True

    def is_enabled(self):
        return self.enabled

    def enable(self):
        self.enabled = True

    def disable(self):
        self.enabled = False


class FakeUpdates:
    def __init__(self):
        self.automatic = True
        self.restart_needed = False
        self.restarted = False

    def is_restart_needed(self):
        return self.restart_needed

    def is_automatic(self):
        return self.automatic

    def set_automatic(self, automatic):
        self.automatic = automatic

    def update(self, on_finished):
        self.restart_needed = True
        on_finished(True)

    def restart(self):
        self.restarted = True


class WindowTest(unittest.TestCase):
    def open(self, state, *displays):
        self.snapshot = Snapshot(state, list(displays))
        self.scale_service = FakeScaleService()
        self.updates = FakeUpdates()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.log_file = Path(directory.name, "state", "last.log")
        window = Window(read_snapshot=lambda: self.snapshot,
                        worker_class=FakeWorker,
                        scale_service=self.scale_service,
                        log_file=self.log_file, app_updates=self.updates)
        window.present()
        self.addCleanup(window.destroy)
        iterate(0.2)
        return window

    def test_states(self):
        cases = (
            ("problem", State.NOT_INSTALLED, [WRONG], True),
            ("not-needed", State.NOT_INSTALLED, [RIGHT], True),
            ("logout", State.LOGOUT_TO_ACTIVATE, [WRONG], True),
            ("active", State.INSTALLED, [RIGHT], True),
            ("outdated", State.OUTDATED, [RIGHT], True),
            ("updated", State.UPDATED, [RIGHT], True),
            ("replaced", State.REPLACED, [WRONG], True),
            ("removed", State.LOGOUT_TO_DEACTIVATE, [RIGHT], True),
            ("two-displays", State.INSTALLED, [RIGHT, SECOND], True),
            ("unsupported", State.UNSUPPORTED, [], False),
        )
        for name, state, displays, has_button in cases:
            with self.subTest(name):
                window = self.open(state, *displays)
                self.assertEqual(window._button.get_visible(), has_button)
                screenshot(window, name)

    def test_scale_switch(self):
        window = self.open(State.INSTALLED, RIGHT)
        window.set_default_size(560, 900)
        row = window._displays.get_last_child().get_row(0)
        self.assertTrue(row.get_active())
        screenshot(window, "switch")
        row.set_active(False)
        self.assertFalse(self.scale_service.enabled)
        row.set_active(True)
        self.assertTrue(self.scale_service.enabled)

    def test_app_updates(self):
        window = self.open(State.INSTALLED, RIGHT)
        window.set_default_size(560, 900)
        row = window._displays.get_last_child().get_row(1)
        row.set_active(False)
        self.assertFalse(self.updates.automatic)
        self.assertFalse(window._restart_banner.get_revealed())
        window.lookup_action("update-app").activate(None)
        self.assertTrue(window._restart_banner.get_revealed())
        screenshot(window, "app-updated")
        window._restart_banner.emit("button-clicked")
        self.assertTrue(self.updates.restarted)

    def test_install(self):
        window = self.open(State.NOT_INSTALLED, WRONG)
        window._button.emit("clicked")
        dialog = window.get_visible_dialog()
        self.assertIsInstance(dialog, Adw.AlertDialog)
        screenshot(window, "confirm")
        self.assertIsNone(window._worker, "must ask first")
        dialog.emit("response::confirm", "confirm")
        dialog.force_close()
        worker = window._worker
        self.assertEqual(worker.command, "install")
        worker.on_progress("build", 0.42)
        self.assertEqual(window._stack.get_visible_child_name(), "progress")
        screenshot(window, "progress")
        window.close()
        self.assertTrue(window.get_visible(), "must stay open while working")

        self.snapshot = Snapshot(State.LOGOUT_TO_ACTIVATE, [WRONG])
        worker.on_finished(True, False)
        self.assertEqual(window._stack.get_visible_child_name(), "overview")

    def test_remove_and_failure(self):
        window = self.open(State.INSTALLED, RIGHT)
        window._button.emit("clicked")
        dialog = window.get_visible_dialog()
        dialog.emit("response::confirm", "confirm")
        dialog.force_close()
        self.assertEqual(window._worker.command, "remove")
        window._worker.on_finished(False, False)
        iterate(0.2)
        self.assertIsInstance(window.get_visible_dialog(), Adw.AlertDialog)
        screenshot(window, "failed")
        self.assertIn("something broke", self.log_file.read_text())
        self.assertIn("something broke", window._read_log())


class ApplicationTest(unittest.TestCase):
    def test_uninstall_dialog(self):
        app = main.Application()
        app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        app.activate()
        self.addCleanup(app.quit)
        iterate(0.2)
        app._ask_uninstall()
        iterate(0.2)
        self.assertIsInstance(app._window.get_visible_dialog(), Adw.AlertDialog)

    def test_update_notification(self):
        app = main.Application()
        sent = []
        app.send_notification = lambda name, _notification: sent.append(name)
        app.withdraw_notification = lambda name: sent.append(f"-{name}")
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory, "db.lck")
            lock.touch()
            state = State.REPLACED
            with mock.patch.object(main, "PACMAN_LOCK", lock), \
                 mock.patch.object(system, "read_state", lambda: state):
                app._check_update()
                self.assertEqual(sent, [], "must wait for pacman")
                lock.unlink()
                iterate(4, until=lambda: sent)
                self.assertEqual(sent, ["update"])
                state = State.OUTDATED
                app._check_update()
                self.assertEqual(sent, ["update", "update"])
                sent.pop()
                state = State.INSTALLED
                app._check_update()
                self.assertEqual(sent, ["update", "-update"])


if __name__ == "__main__":
    Adw.init()
    main.load_css()
    unittest.main()
