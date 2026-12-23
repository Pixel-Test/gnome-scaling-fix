# SPDX-License-Identifier: GPL-2.0-or-later
"""Updates of the app itself. The work is done by the app-update script."""

import subprocess
from collections.abc import Callable
from pathlib import Path

from gi.repository import Gio, GLib

ROOT = Path(__file__).resolve().parent.parent
DISABLED = Path(GLib.get_user_config_dir(), "mutter-fractional-fix",
                "no-automatic-updates")


def read_version() -> str:
    """The version on disk, which is newer than the running one after an update."""
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


RUNNING_VERSION = read_version()


def is_restart_needed() -> bool:
    return read_version() not in ("", RUNNING_VERSION)


def is_automatic() -> bool:
    return not DISABLED.exists()


def set_automatic(automatic: bool) -> None:
    if automatic:
        DISABLED.unlink(missing_ok=True)
    else:
        DISABLED.parent.mkdir(parents=True, exist_ok=True)
        DISABLED.touch()


def update(on_finished: Callable[[bool], None]) -> None:
    """Looks for a new version and installs it. Reports whether that worked."""
    process = Gio.Subprocess.new([str(ROOT / "app-update"), "now"],
                                 Gio.SubprocessFlags.NONE)
    process.wait_async(None, lambda source, result: on_finished(
        source.wait_finish(result) and source.get_successful()))


def restart() -> None:
    """Starts the new version once this one has quit."""
    subprocess.Popen(  # pylint: disable=consider-using-with
        ["sh", "-c", 'sleep 1; exec "$0"', str(ROOT / "app" / "main.py")],
        start_new_session=True)
