# SPDX-License-Identifier: GPL-2.0-or-later
"""Shows what games render compared to what the display has."""

import math

from gi.repository import Adw, Gtk

from system import Display
from translations import _, format_number


def _format_size(width: int, height: int) -> str:
    return f"{width} × {height}"


class SizeComparison(Gtk.DrawingArea):
    """The display as a filled screen, the rendered size as an outline."""

    def __init__(self, display: Display):
        super().__init__(content_height=190, hexpand=True,
                         accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self._display = display
        self.set_draw_func(self._draw)

    @staticmethod
    def _rounded_rectangle(cr, x, y, width, height, radius):
        cr.new_sub_path()
        cr.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
        cr.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
        cr.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
        cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
        cr.close_path()

    def _draw(self, _area, cr, width, height):
        display = self._display
        margin = 16
        scale = min(
            (width - 2 * margin) / max(display.x11_width, display.width),
            (height - 2 * margin) / max(display.x11_height, display.height))
        screen = (display.width * scale, display.height * scale)
        rendered = (display.x11_width * scale, display.x11_height * scale)
        accent = Adw.StyleManager.get_default().get_accent_color_rgba()

        if not display.is_exact:
            warning = self.get_color()
            x, y = (width - rendered[0]) / 2, (height - rendered[1]) / 2
            self._rounded_rectangle(cr, x, y, *rendered, 10)
            cr.set_source_rgba(warning.red, warning.green, warning.blue, 0.14)
            cr.fill_preserve()
            cr.set_source_rgba(warning.red, warning.green, warning.blue, 0.9)
            cr.set_line_width(2)
            cr.set_dash([6, 5])
            cr.stroke()
            cr.set_dash([])

        x, y = (width - screen[0]) / 2, (height - screen[1]) / 2
        self._rounded_rectangle(cr, x, y, *screen, 8)
        cr.set_source_rgb(accent.red, accent.green, accent.blue)
        cr.fill()


class DisplayCard(Adw.PreferencesGroup):
    def __init__(self, display: Display):
        super().__init__(title=display.name)

        comparison = SizeComparison(display)
        comparison.add_css_class("warning")
        overlay = Gtk.Overlay(child=comparison)
        label = Gtk.Label(label=_format_size(display.width, display.height))
        label.add_css_class("on-screen")
        overlay.add_overlay(label)
        frame = Adw.PreferencesRow(child=overlay, activatable=False,
                                   focusable=False)
        self.add(frame)

        self.add(self._row(
            _("Display"),
            f"{_format_size(display.width, display.height)}, "
            f"{round(display.refresh_rate)} Hz"))
        self.add(self._row(_("Scale"), f"{round(display.scale * 100)} %"))

        if display.is_exact:
            subtitle, style = _("Matches your display"), "success"
        else:
            subtitle = _("{ratio} times the pixels of your display").format(
                ratio=format_number(display.pixel_ratio))
            style = "warning"
        self.add(self._row(
            _("Games See"),
            _format_size(display.x11_width, display.x11_height),
            subtitle, style))

    @staticmethod
    def _row(title: str, value: str, subtitle: str = "",
             style: str = "dimmed") -> Adw.ActionRow:
        row = Adw.ActionRow(title=title, subtitle=subtitle)
        label = Gtk.Label(label=value)
        label.add_css_class("numeric")
        label.add_css_class(style)
        row.add_suffix(label)
        return row
