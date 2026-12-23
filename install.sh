#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Downloads the newest release and adds the app to your app grid:
#   curl -fsSL https://raw.githubusercontent.com/Pixel-Test/gnome-scaling-fix/main/install.sh | bash
#
# Only changes files in your home folder. The fix itself is installed in the app.

set -euo pipefail

REPO=${MUTTER_FRACTIONAL_FIX_REPO:-https://github.com/Pixel-Test/gnome-scaling-fix}

die() { printf 'error: %s\n' "$*" >&2; exit 1; }

# In a function, so that nothing runs if the download is cut off
main() {
  (( EUID != 0 )) || die "run this as your normal user"
  local tag url packages="python-gobject and libadwaita"
  if [[ -e /run/ostree-booted ]]; then
    die "image-based systems such as Silverblue and Bazzite are not supported"
  elif [[ -e /etc/fedora-release ]] && command -v dnf >/dev/null; then
    packages="python3-gobject and libadwaita"
  elif command -v pacman >/dev/null; then
    command -v makepkg >/dev/null && command -v git >/dev/null &&
      command -v cc >/dev/null || die "please install base-devel and git"
  else
    die "this needs Fedora or an Arch-based distribution"
  fi
  command -v gnome-shell >/dev/null || die "this is only for GNOME"
  python3 -c 'import gi; gi.require_version("Adw", "1")' 2>/dev/null ||
    die "please install $packages"

  url=$(curl -fsSL -o /dev/null -w '%{url_effective}' "$REPO/releases/latest") ||
    die "could not reach $REPO"
  tag=$(sed -nE 's|.*/releases/tag/(v[0-9]+(\.[0-9]+)*)$|\1|p' <<<"$url")
  [[ -n $tag ]] || die "no release found at $REPO"

  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  mkdir "$work/source"
  curl -fsSL "$REPO/archive/refs/tags/$tag.tar.gz" |
    tar -xz -C "$work/source" --strip-components=1
  "$work/source/app-setup" install
}

main
