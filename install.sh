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
  local tool tag
  for tool in git pacman makepkg cc gnome-shell; do
    command -v "$tool" >/dev/null ||
      die "'$tool' not found. This needs GNOME, an Arch-based system and base-devel."
  done
  python3 -c 'import gi; gi.require_version("Adw", "1")' 2>/dev/null ||
    die "please install python-gobject and libadwaita"

  tag=$(GIT_TERMINAL_PROMPT=0 git ls-remote --tags --refs "$REPO" 'v*' |
    sed -nE 's|.*refs/tags/(v[0-9]+(\.[0-9]+)*)$|\1|p' | sort -V | tail -1)
  [[ -n $tag ]] || die "no release found at $REPO"

  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  # Not "clone --branch", which prints a warning for annotated tags
  git init --quiet "$work/source"
  git -C "$work/source" fetch --quiet --depth 1 "$REPO" "refs/tags/$tag"
  git -C "$work/source" checkout --quiet FETCH_HEAD
  "$work/source/app-setup" install
}

main
