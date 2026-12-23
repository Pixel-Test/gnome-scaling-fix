# SPDX-License-Identifier: GPL-2.0-or-later
"""Runs mutter-fractional-fix in the background and follows its progress."""

import os
import re
import signal
from collections.abc import Callable
from pathlib import Path

from gi.repository import Gio, GLib

SCRIPT = Path(__file__).resolve().parent.parent / "mutter-fractional-fix"

# Where each step starts and ends on the progress bar
STAGES = {
    "download": (0.00, 0.05),
    "dependencies": (0.05, 0.10),
    "build": (0.10, 0.85),
    "test": (0.85, 0.95),
    "install": (0.95, 1.00),
    "remove": (0.10, 1.00),
    "cleanup": (0.95, 1.00),
}
# Interrupting the package manager could leave a half-installed package behind
UNINTERRUPTIBLE = {"dependencies", "install", "remove", "cleanup"}
EXCERPT_LINES = 15


class Worker:
    def __init__(self, command: str,
                 on_progress: Callable[[str, float], None],
                 on_finished: Callable[[bool, bool], None],
                 script: Path = SCRIPT):
        self.log: list[str] = []
        self.stage = "download"
        self.error: str | None = None  # what kind of problem occurred
        self.error_output: list[str] = []
        self._cancelled = False
        self._on_progress = on_progress
        self._on_finished = on_finished

        launcher = Gio.SubprocessLauncher.new(
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        # setsid: an own process group, so that cancelling reaches the compiler
        self._process = launcher.spawnv(["setsid", str(script), command])
        self._output = self._process.get_stdout_pipe()
        self._incomplete_line = b""
        self._read_output()

    @property
    def can_cancel(self) -> bool:
        return not self._cancelled and self.stage not in UNINTERRUPTIBLE

    def cancel(self) -> None:
        if self.can_cancel:
            self._cancelled = True
            os.killpg(int(self._process.get_identifier()), signal.SIGTERM)

    def _read_output(self) -> None:
        self._output.read_bytes_async(4096, GLib.PRIORITY_DEFAULT, None,
                                      self._on_output)

    def _on_output(self, stream, result) -> None:
        data = stream.read_bytes_finish(result).get_data()
        if not data:
            if self._incomplete_line:
                self._handle_line(self._incomplete_line.decode(errors="replace"))
            self._process.wait_async(None, self._on_exit)
            return
        *lines, self._incomplete_line = (self._incomplete_line + data).split(b"\n")
        for line in lines:
            self._handle_line(line.decode(errors="replace"))
        self._read_output()

    def _handle_line(self, line: str) -> None:
        fraction = 0.0
        if line.startswith("@stage "):
            self.stage = line.split()[1]
        elif line.startswith("@error "):
            self.error = line.split()[1]
            # Cleaning up may add more output, so remember it now
            self.error_output = self._last_lines()
            return
        else:
            self.log.append(line)
            # The compiler reports its progress as "[12/4005] ..."
            match = re.match(r"\[(\d+)/(\d+)\]", line)
            if self.stage != "build" or not match:
                return
            fraction = int(match[1]) / int(match[2])
        start, end = STAGES.get(self.stage, (0.0, 1.0))
        self._on_progress(self.stage, start + (end - start) * fraction)

    def _last_lines(self) -> list[str]:
        return [line for line in self.log if line.strip()][-EXCERPT_LINES:]

    def _on_exit(self, process, result) -> None:
        process.wait_finish(result)
        success = process.get_if_exited() and process.get_exit_status() == 0
        if not success and not self.error:
            self.error_output = self._last_lines()
        self._on_finished(success, self._cancelled)
