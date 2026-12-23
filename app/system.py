# SPDX-License-Identifier: GPL-2.0-or-later
"""Finds out about monitors, scales and the installed Mutter."""

import enum
import math
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio, GLib

# Knows how the distribution manages packages
SCRIPT = Path(__file__).resolve().parent.parent / "mutter-fractional-fix"


class State(enum.Enum):
    UNSUPPORTED = enum.auto()
    NOT_INSTALLED = enum.auto()
    INSTALLED = enum.auto()
    OUTDATED = enum.auto()
    # A Mutter update brought back the original package
    REPLACED = enum.auto()
    # The fix works, but the running Mutter has an older version of it
    UPDATED = enum.auto()
    LOGOUT_TO_ACTIVATE = enum.auto()
    LOGOUT_TO_DEACTIVATE = enum.auto()


@dataclass(frozen=True)
class Display:
    connector: str
    name: str
    width: int
    height: int
    refresh_rate: float
    scale: float
    # What X11 apps and games see
    x11_width: int
    x11_height: int

    @property
    def pixel_ratio(self) -> float:
        return (self.x11_width * self.x11_height) / (self.width * self.height)

    @property
    def is_exact(self) -> bool:
        # Scaling may be off by a pixel due to rounding
        return (abs(self.x11_width - self.width) <= 1 and
                abs(self.x11_height - self.height) <= 1)


def parse_xrandr(output: str) -> dict[str, tuple[int, int]]:
    """Returns the size of each connected output."""
    pattern = r"^(\S+) connected (?:primary )?(\d+)x(\d+)\+"
    return {name: (int(width), int(height))
            for name, width, height in re.findall(pattern, output, re.M)}


def read_x11_sizes() -> dict[str, tuple[int, int]]:
    if not shutil.which("xrandr"):
        return {}
    try:
        result = subprocess.run(["xrandr", "--current"], capture_output=True,
                                text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_xrandr(result.stdout)


def parse_displays(state, x11_sizes: dict[str, tuple[int, int]],
                   fix_active: bool) -> list[Display]:
    """Combines the reply of Mutter's GetCurrentState with the X11 sizes."""
    _serial, monitors, logical_monitors, _properties = state
    highest_scale = max((logical[2] for logical in logical_monitors), default=1)
    x11_scale = highest_scale if fix_active else math.ceil(highest_scale)

    layout = {}
    for _x, _y, scale, transform, _primary, specs, _props in logical_monitors:
        for spec in specs:
            layout[spec[0]] = (scale, transform)

    displays = []
    for spec, modes, properties in monitors:
        connector, _vendor, product, _serial_number = spec
        mode = next((m for m in modes if m[6].get("is-current")), None)
        if mode is None or connector not in layout:
            continue
        width, height, refresh_rate = mode[1:4]
        scale, transform = layout[connector]
        if transform % 2:  # rotated by 90 or 270 degrees
            width, height = height, width
        # Without xrandr, calculate it the way Mutter does
        x11_width, x11_height = x11_sizes.get(connector, (
            round(round(width / scale) * x11_scale),
            round(round(height / scale) * x11_scale)))
        displays.append(Display(
            connector, properties.get("display-name", product), width, height,
            refresh_rate, scale, x11_width, x11_height))
    return displays


def read_displays(fix_active: bool) -> list[Display]:
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    reply = bus.call_sync(
        "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
        "org.gnome.Mutter.DisplayConfig", "GetCurrentState", None, None,
        Gio.DBusCallFlags.NONE, 5000, None)
    return parse_displays(reply.unpack(), read_x11_sizes(), fix_active)


def is_mutter_replaced(proc: Path = Path("/proc")) -> bool:
    """Whether GNOME Shell still runs a Mutter that has since been replaced."""
    for process in proc.glob("[0-9]*"):
        try:
            if (process.stat().st_uid == os.getuid() and
                    (process / "comm").read_text().strip() == "gnome-shell"):
                return bool(re.search(r"/libmutter-\d+\.so\S* \(deleted\)$",
                                      (process / "maps").read_text(), re.M))
        except OSError:
            continue
    return False


def read_package_state() -> str:
    """One of: unsupported, none, installed, outdated, replaced."""
    result = subprocess.run([str(SCRIPT), "state"], capture_output=True,
                            text=True, check=False)
    return result.stdout.strip()


def are_packages_changing() -> bool:
    """Whether the package manager is running right now."""
    return subprocess.run([str(SCRIPT), "busy"], capture_output=True,
                          check=False).returncode == 0


def is_fix_installed() -> bool:
    return read_package_state() in ("installed", "outdated")


def read_state() -> State:
    if (os.environ.get("XDG_SESSION_TYPE") != "wayland" or
            "GNOME" not in os.environ.get("XDG_CURRENT_DESKTOP", "")):
        return State.UNSUPPORTED
    match read_package_state():
        case "installed":
            return (State.LOGOUT_TO_ACTIVATE if is_mutter_replaced()
                    else State.INSTALLED)
        case "outdated":
            return State.OUTDATED
        case "replaced":
            return State.REPLACED
        case "none":
            return (State.LOGOUT_TO_DEACTIVATE if is_mutter_replaced()
                    else State.NOT_INSTALLED)
        case _:
            return State.UNSUPPORTED


@dataclass(frozen=True)
class Snapshot:
    state: State
    displays: list[Display]


def is_fix_running(displays: list[Display]) -> bool:
    """Whether X11 apps see a size that they only get with the fix."""
    display = max(displays, key=lambda item: item.scale, default=None)
    return (display is not None and display.is_exact and
            abs(display.scale - round(display.scale)) > 0.01)


def read_snapshot() -> Snapshot:
    state = read_state()
    try:
        displays = read_displays(
            state in (State.INSTALLED, State.OUTDATED,
                      State.LOGOUT_TO_DEACTIVATE))
    except GLib.Error:
        displays = []
    if state is State.LOGOUT_TO_ACTIVATE and is_fix_running(displays):
        state = State.UPDATED
    return Snapshot(state, displays)


def log_out() -> None:
    """Shows GNOME's own logout confirmation."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    bus.call("org.gnome.SessionManager", "/org/gnome/SessionManager",
             "org.gnome.SessionManager", "Logout", GLib.Variant("(u)", (0,)),
             None, Gio.DBusCallFlags.NONE, -1, None, None)
