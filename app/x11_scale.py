#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tells X11 apps the exact scale, so that they have the right size.

GNOME only announces whole scales to X11 apps. At 133 % it says 100 %, so they
look too small. This keeps the font resolution, which most toolkits derive their
scale from, in line with the actual scale. It's announced in two places:
  - the X resource "Xft.dpi": Steam, SDL, Qt, ...
  - XSETTINGS, through GNOME's own override setting: GTK, Chromium, Electron, ...
"""

import argparse
import ctypes
import ctypes.util
import re
import subprocess

from gi.repository import Gio, GLib

SERVICE = "mutter-fractional-fix-x11-scale.service"
OVERRIDES_SCHEMA = "org.gnome.settings-daemon.plugins.xsettings"
OVERRIDES_KEY = "overrides"
OUR_OVERRIDES = ("Xft/DPI", "Gdk/UnscaledDPI", "Gtk/CursorThemeSize")
LAYOUT_MODE_LOGICAL = 1


### Calculations ###

def layout_width(state) -> int:
    """Width of all displays together, before scaling for X11."""
    _serial, monitors, logical_monitors, _properties = state
    sizes = {}
    for spec, modes, _props in monitors:
        for mode in modes:
            if mode[6].get("is-current"):
                sizes[spec[0]] = mode[1:3]
    right = 0
    for x, _y, scale, transform, _primary, specs, _props in logical_monitors:
        size = sizes.get(specs[0][0]) if specs else None
        if size:
            right = max(right, x + round(size[transform % 2] / scale))
    return right


def exact_scale(x11_width: int, width: int) -> float:
    # Whole pixels make this slightly inexact, 1.3333 is precise enough
    return round(x11_width / width, 3) if width else 1.0


def update_resources(resources: str, values: dict[str, int]) -> str:
    """Replaces the values in an X resource string and keeps the rest."""
    for name, value in values.items():
        line = f"{name}:\t{value}\n"
        resources, count = re.subn(rf"^{re.escape(name)}:.*\n?", line,
                                   resources, flags=re.M)
        if not count:
            if resources and not resources.endswith("\n"):
                resources += "\n"
            resources += line
    return resources


def make_overrides(scale: float, window_scale: int, text_scale: float,
                   cursor_size: int) -> dict[str, int]:
    if scale == window_scale:
        return {}  # what GNOME announces is right already
    dpi = 96 * 1024 * text_scale * scale
    return dict(zip(OUR_OVERRIDES, (
        round(dpi), round(dpi / window_scale), round(cursor_size * scale))))


### Applying them ###

def set_overrides(settings: Gio.Settings, ours: dict[str, int]) -> None:
    """Sets our overrides and keeps those of the user."""
    current = settings.get_value(OVERRIDES_KEY)
    builder = GLib.VariantBuilder(GLib.VariantType("a{sv}"))
    for index in range(current.n_children()):
        entry = current.get_child_value(index)
        if entry.get_child_value(0).get_string() not in OUR_OVERRIDES:
            builder.add_value(entry)
    for name, value in ours.items():
        builder.add_value(GLib.Variant.new_dict_entry(
            GLib.Variant("s", name),
            GLib.Variant("v", GLib.Variant("i", value))))
    new = builder.end()
    if not new.equal(current):
        settings.set_value(OVERRIDES_KEY, new)
        settings.sync()


class RootWindow:
    """The few Xlib calls needed to follow and change X resources."""

    PROPERTY_CHANGE_MASK = 1 << 22
    XA_RESOURCE_MANAGER = 23
    XA_STRING = 31

    def __init__(self):
        lib = ctypes.CDLL(ctypes.util.find_library("X11"))
        pointer, window = ctypes.c_void_p, ctypes.c_ulong
        for name, result, arguments in (
                ("XOpenDisplay", pointer, [ctypes.c_char_p]),
                ("XDefaultRootWindow", window, [pointer]),
                ("XConnectionNumber", ctypes.c_int, [pointer]),
                ("XSelectInput", ctypes.c_int, [pointer, window, ctypes.c_long]),
                ("XPending", ctypes.c_int, [pointer]),
                ("XNextEvent", ctypes.c_int, [pointer, pointer]),
                ("XFlush", ctypes.c_int, [pointer]),
                ("XFree", ctypes.c_int, [pointer]),
                ("XGetGeometry", ctypes.c_int, [pointer, window] + 7 * [pointer]),
                ("XGetWindowProperty", ctypes.c_int,
                 [pointer, window, window, ctypes.c_long, ctypes.c_long,
                  ctypes.c_int, window] + 5 * [pointer]),
                ("XChangeProperty", ctypes.c_int,
                 [pointer, window, window, window, ctypes.c_int, ctypes.c_int,
                  ctypes.c_char_p, ctypes.c_int])):
            function = getattr(lib, name)
            function.restype, function.argtypes = result, arguments
        self._lib = lib
        self._display = lib.XOpenDisplay(None)
        if not self._display:
            raise SystemExit("cannot connect to the X server")
        self._window = lib.XDefaultRootWindow(self._display)
        lib.XSelectInput(self._display, self._window, self.PROPERTY_CHANGE_MASK)
        lib.XFlush(self._display)

    @property
    def connection(self) -> int:
        return self._lib.XConnectionNumber(self._display)

    def discard_events(self) -> None:
        event = ctypes.create_string_buffer(192)  # sizeof (XEvent)
        while self._lib.XPending(self._display):
            self._lib.XNextEvent(self._display, event)

    def get_width(self) -> int:
        root = ctypes.c_ulong()
        position = [ctypes.c_int(), ctypes.c_int()]
        sizes = [ctypes.c_uint() for _ in range(4)]
        self._lib.XGetGeometry(
            self._display, self._window,
            *(ctypes.byref(value) for value in (root, *position, *sizes)))
        return sizes[0].value

    def get_resources(self) -> str:
        kind, count, left = (ctypes.c_ulong() for _ in range(3))
        bits = ctypes.c_int()
        data = ctypes.c_void_p()
        self._lib.XGetWindowProperty(
            self._display, self._window, self.XA_RESOURCE_MANAGER, 0, 1 << 20,
            False, self.XA_STRING, *(ctypes.byref(value) for value in
                                     (kind, bits, count, left, data)))
        if not data:
            return ""
        text = ctypes.string_at(data, count.value).decode("latin-1")
        self._lib.XFree(data)
        return text

    def set_resources(self, resources: str) -> None:
        data = resources.encode("latin-1")
        self._lib.XChangeProperty(
            self._display, self._window, self.XA_RESOURCE_MANAGER,
            self.XA_STRING, 8, 0, data, len(data))
        self._lib.XFlush(self._display)


def announce_resources(root: RootWindow, scale: float, text_scale: float,
                       cursor_size: int) -> bool:
    resources = root.get_resources()
    updated = update_resources(resources, {
        "Xft.dpi": round(96 * text_scale * scale),
        "Xcursor.size": round(cursor_size * scale)})
    if updated == resources:
        return False
    root.set_resources(updated)
    return True


def _call(bus: Gio.DBusConnection, name: str, interface: str, method: str,
          arguments=None) -> tuple:
    return bus.call_sync(
        name, "/" + name.replace(".", "/"), interface, method, arguments, None,
        Gio.DBusCallFlags.NONE, 5000, None).unpack()


def read_window_scale(bus: Gio.DBusConnection) -> int:
    """The whole scale that GNOME announces itself."""
    name = "org.gnome.Mutter.X11"
    return _call(bus, name, "org.freedesktop.DBus.Properties", "Get",
                 GLib.Variant("(ss)", (name, "UiScalingFactor")))[0]


class Service:
    """Applies the scale and does so again whenever something changes."""

    def __init__(self):
        self._pending = 0
        self._root = RootWindow()
        self._bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self._interface = Gio.Settings.new("org.gnome.desktop.interface")
        self._xsettings = Gio.Settings.new(OVERRIDES_SCHEMA)

        for key in ("text-scaling-factor", "cursor-size"):
            self._interface.connect(f"changed::{key}", self._queue)
            self._interface.get_value(key)  # needed to receive the signal
        for name, interface, signal in (
                ("org.gnome.Mutter.DisplayConfig",
                 "org.gnome.Mutter.DisplayConfig", "MonitorsChanged"),
                ("org.gnome.Mutter.X11",
                 "org.freedesktop.DBus.Properties", "PropertiesChanged")):
            self._bus.signal_subscribe(name, interface, signal, None, None,
                                       Gio.DBusSignalFlags.NONE, self._queue)
        # GNOME writes the X resources as well, correct them afterwards
        GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, self._root.connection,
                              GLib.IOCondition.IN, self._on_x_event)
        self.apply()

    def _on_x_event(self, *_args) -> bool:
        self._root.discard_events()
        self._queue()
        return GLib.SOURCE_CONTINUE

    def _queue(self, *_args) -> None:
        # Changes come in bursts, and GNOME needs a moment to react to them too
        if not self._pending:
            self._pending = GLib.timeout_add(300, self.apply)

    def apply(self) -> bool:
        self._pending = 0
        try:
            name = "org.gnome.Mutter.DisplayConfig"
            state = _call(self._bus, name, name, "GetCurrentState")
            window_scale = read_window_scale(self._bus)
        except GLib.Error as error:
            print(f"Cannot read the scale: {error.message}", flush=True)
            return GLib.SOURCE_REMOVE
        if state[3].get("layout-mode", LAYOUT_MODE_LOGICAL) != LAYOUT_MODE_LOGICAL:
            set_overrides(self._xsettings, {})
            return GLib.SOURCE_REMOVE

        scale = exact_scale(self._root.get_width(), layout_width(state))
        text_scale = self._interface.get_double("text-scaling-factor")
        cursor_size = self._interface.get_int("cursor-size")
        set_overrides(self._xsettings, make_overrides(
            scale, window_scale, text_scale, cursor_size))
        if announce_resources(self._root, scale, text_scale, cursor_size):
            print(f"Announced a scale of {scale}", flush=True)
        return GLib.SOURCE_REMOVE


### Turning it on and off ###

def _systemctl(*arguments: str) -> bool:
    return subprocess.run(["systemctl", "--user", "--quiet", *arguments],
                          check=False, capture_output=True).returncode == 0


def is_available() -> bool:
    return _systemctl("cat", SERVICE)


def is_enabled() -> bool:
    return _systemctl("is-enabled", SERVICE)


def enable() -> None:
    _systemctl("enable", "--now", SERVICE)


def disable() -> None:
    _systemctl("disable", "--now", SERVICE)
    set_overrides(Gio.Settings.new(OVERRIDES_SCHEMA), {})
    try:
        window_scale = read_window_scale(Gio.bus_get_sync(Gio.BusType.SESSION))
    except GLib.Error:
        return  # no X server, so nothing to restore
    interface = Gio.Settings.new("org.gnome.desktop.interface")
    announce_resources(RootWindow(), window_scale,
                       interface.get_double("text-scaling-factor"),
                       interface.get_int("cursor-size"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("run", "enable", "disable"))
    command = parser.parse_args().command
    if command == "run":
        _service = Service()
        GLib.MainLoop().run()
    elif command == "enable":
        enable()
    else:
        disable()


if __name__ == "__main__":
    main()
