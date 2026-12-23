# SPDX-License-Identifier: GPL-2.0-or-later
# shellcheck shell=bash disable=SC2034
#
# Packaging for Arch-based distributions, used by mutter-fractional-fix

readonly PACKAGING_REPO=https://gitlab.archlinux.org/archlinux/packaging/packages/mutter.git
readonly HOOK=/etc/pacman.d/hooks/$MARKER.hook
readonly INSTALLED_MARK=$HOOK

is_patched() { pacman -T "$MARKER" >/dev/null; }
is_up_to_date() { pacman -T "$MARKER>=$REVISION" >/dev/null; }
is_busy() { [[ -e $(pacman-conf DBPath)/db.lck ]]; }
installed_version() { pacman -Q mutter 2>/dev/null | cut -d' ' -f2; }
installed_packages() { pacman -Qq | sort; }

check_tools() {
  local tool
  for tool in makepkg git cc; do
    command -v "$tool" >/dev/null ||
      fail tools "'$tool' not found, please install base-devel"
  done
  ! is_busy || fail busy "another package installation is running"
}

run_makepkg() {
  # makepkg keeps its downloads in bare repositories, which Git refuses to use
  # with safe.bareRepository=explicit. Allow it for this one call only.
  local git_config="${GIT_CONFIG_PARAMETERS:+$GIT_CONFIG_PARAMETERS }'safe.bareRepository=all'"
  # PKGDEST could be set in makepkg.conf, keep the result where we expect it
  (cd "$CACHE/package" &&
    GIT_CONFIG_PARAMETERS=$git_config PKGDEST=$CACHE/package makepkg "$@")
}

fetch_sources() {
  local version tag status=0
  # Rebuilds by derivatives (51.2-2.1) and our own package have the tag 51.2-2
  version=$(installed_version)
  tag=${version%-*}-$(cut -d. -f1 <<<"${version##*-}")
  git ls-remote --exit-code --tags "$PACKAGING_REPO" "$tag" >/dev/null || status=$?
  (( status != 2 )) || fail packaging "no Arch packaging found for Mutter $tag"
  git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$tag" \
    "$PACKAGING_REPO" "$CACHE/package" ||
    fail download "could not download the packaging"
  cp "$PATCH" "$CACHE/package/"

  # Extend the official PKGBUILD instead of replacing it, so that whatever the
  # distribution does for this version is kept.
  cat >>"$CACHE/package/PKGBUILD" <<PKGBUILD

### Added by mutter-fractional-fix ###
pkgrel=\${pkgrel%%.*}.9$REVISION
source+=("${PATCH##*/}")
b2sums+=("$(b2sum "$PATCH" | cut -d' ' -f1)")
eval "\$(declare -f prepare | sed '1s/prepare/_distro_prepare/')"
eval "\$(declare -f package_mutter | sed '1s/package_mutter/_distro_package_mutter/')"
prepare() {
  (_distro_prepare)
  git -C "\$srcdir/mutter" apply --verbose "\$srcdir/${PATCH##*/}" ||
    { touch "\$startdir/patch-failed"; return 1; }
}
package_mutter() {
  _distro_package_mutter
  provides+=($MARKER=$REVISION)
}
PKGBUILD

  # Find out whether the patch fits before asking for a password
  if ! run_makepkg --nobuild --nodeps; then
    [[ ! -e $CACHE/package/patch-failed ]] || patch_does_not_fit
    fail download "could not download or prepare the source code"
  fi
}

# Prints what root_install_deps has to install, nothing if all is there
missing_build_deps() {
  local deps
  mapfile -t deps < <(cd "$CACHE/package" && makepkg --printsrcinfo |
    awk '$1 == "pkgname" { exit }
         $1 ~ /^(make|check)?depends$/ { print $3 }')
  pacman -T "${deps[@]}" || true
}

build_packages() { # [MAKEPKG_OPTION...]
  run_makepkg --noextract "$@"
}

# Prints the built packages that replace installed ones
built_packages() {
  local packages=("$CACHE"/package/mutter-[0-9]*.pkg.tar.*)
  [[ ! -f ${packages[0]} ]] || printf '%s\n' "${packages[0]}"
}

extract_package() { # FILE DIRECTORY
  bsdtar -xf "$1" -C "$2"
}

### Run as root ###

root_install_deps() { # PACKAGE...
  pacman -S --noconfirm --needed --asdeps -- "$@"
}

root_remove_deps() { # PACKAGE...
  pacman -Rn --noconfirm -- "$@"
}

root_install_packages() { # FILE...
  pacman -U --noconfirm -- "$@"
}

root_restore_packages() {
  pacman -S --noconfirm mutter
}

# Distribution updates replace the patched package. Never block those, just
# tell the user about it.
root_mark_installed() {
  install -Dm644 /dev/stdin "$HOOK" <<HOOK
[Trigger]
Operation = Install
Operation = Upgrade
Type = Package
Target = mutter

[Action]
Description = Checking for the Mutter fractional scaling fix...
When = PostTransaction
Exec = /bin/sh -c 'pacman -T $MARKER >/dev/null || echo "The update replaced the fractional scaling fix. Install it again to keep it."'
HOOK
}
