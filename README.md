# GNOME Scaling Fix: real resolution for X11 games

[Deutsch](README.de.md)

With a fractional display scale (125 %, 133 %, 150 %, …), GNOME makes X11 apps
and games render at a much higher resolution than the monitor has, and then
scales the result down. This patch makes them see the real resolution.

What X11 clients see on a 3840×2160 monitor, measured with Mutter 51.2:

| Scale | Original  | With the fix |
|-------|-----------|--------------|
| 100 % | 3840×2160 | 3840×2160    |
| 125 % | 6144×3456 | 3840×2160    |
| 133 % | 5760×3240 | 3840×2160    |
| 150 % | 5120×2880 | 3840×2160    |
| 167 % | 4608×2592 | 3840×2160    |
| 175 % | 4608×2592 | 3840×2160    |
| 200 % | 3840×2160 | 3840×2160    |
| 250 % | 4608×2592 | 3840×2160    |
| 300 % | 3840×2160 | 3840×2160    |

## Usage

Requires GNOME on Wayland and one of:

| Distribution | GNOME | Tested |
|--------------|-------|--------|
| Arch-based (needs `base-devel` and `git`) | 51 | CachyOS, on a real desktop |
| Fedora 45 | 51 | in a container, not yet with a real desktop and games |
| Fedora 44 | 50 | in a container, not yet with a real desktop and games |

Image-based systems such as Silverblue and Bazzite aren't supported.

### App

```bash
curl -fsSL https://raw.githubusercontent.com/Pixel-Test/gnome-scaling-fix/main/install.sh | bash
```

This adds "Scaling Fix" to your app grid and only changes files in your home
folder. From a copy of this repository, `./app-setup install` does the same.

It shows your displays, their scale and what games see, and installs or removes
the fix with a click. The app's menu, or `./app-setup uninstall`, removes the app
again.

The app updates itself from the releases of this repository, after login and once
a day. You can turn that off in the app. If a new version changes the fix itself,
it asks you first.

### Terminal

```bash
./mutter-fractional-fix install   # build, test and install
./mutter-fractional-fix remove    # restore the original package
./mutter-fractional-fix status
```

Without an argument it shows a menu.

**Log out and back in after installing or removing**, until then GNOME keeps
running the previous version.

`install` rebuilds your distribution's own Mutter version with
[one patch](patches), and tests the result in a
separate headless session before installing it. If anything fails, nothing is
installed.

## Good to know

- **Updates replace the fix.** A Mutter update installs the original package
  again, then run `install` once more. A new Mutter version may need an updated patch.
- **After a Mutter update** the app notices that the fix is gone, sends a
  notification and adds it again with one click. If the patch doesn't fit the new
  version yet, it says so and changes nothing.
- **Sharp X11 windows.** Mutter only aligns Wayland windows to physical pixels.
  The patch does so for X11 windows too, otherwise they'd be blurry at fractional
  scales. On several monitors with different scales, only the ones with the
  highest scale are perfectly sharp.
- **Size of X11 apps.** GNOME only announces whole scales to X11 apps, so Steam
  and others would look too small at 125 % or 133 %. `app-setup` therefore sets up
  a small background service that announces the exact scale. There is a switch
  for it in the app. Restart the affected apps after changing it.
- **Changing the scale while apps are open.** Windows stay sharp, but restart X11
  apps to get the right size. Until then, windows with a fixed size can have a
  frame that's too big or small, see the
  [open proposal for Mutter](https://gitlab.gnome.org/GNOME/mutter/-/merge_requests/5543).
- **Log of the last run:** `~/.local/state/mutter-fractional-fix/last.log`, also
  in the menu of the app.
- **Several monitors:** Xwayland has a single scale, that of the monitor with the
  highest one. On the others, X11 apps still see a higher resolution.
- **If the desktop doesn't start:** switch to a text console with
  Ctrl+Alt+F3, log in and run
  `sudo pacman -S mutter`, or on Fedora
  `sudo dnf distro-sync mutter mutter-common`.

## Tests

`tests/run.sh [MUTTER_BINARY]` checks the table above and that windows keep
their size. It doesn't touch the running session.

`tests/test_app.py` tests the app without changing the system. To run it on an
invisible display:

```bash
dbus-run-session -- mutter --headless --virtual-monitor 1920x1200 -- python3 tests/test_app.py
```

This is an unofficial patch, not affiliated with the GNOME project. License:
GPL-2.0-or-later, like Mutter.
