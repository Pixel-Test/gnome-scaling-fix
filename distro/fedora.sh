# SPDX-License-Identifier: GPL-2.0-or-later
# shellcheck shell=bash disable=SC2034
#
# Packaging for Fedora, used by mutter-fractional-fix

readonly KOJI=https://kojipkgs.fedoraproject.org/packages/mutter
readonly INSTALLED_MARK=/var/lib/mutter-fractional-fix/installed
readonly RPM_LOCK=/usr/lib/sysimage/rpm/.rpm.lock
# Needed for building and testing, in addition to what Mutter itself requires
readonly TOOLS=(rpm-build dnf5-plugins git-core gcc cpio libX11-devel
  dbus-daemon procps-ng)

provided_revision() {
  rpm -q --qf '[%{PROVIDENAME} %{PROVIDEVERSION}\n]' mutter 2>/dev/null |
    awk -v name="$MARKER" '$1 == name { print $2; exit }'
}
is_patched() { [[ -n $(provided_revision) ]]; }
is_up_to_date() { (( $(provided_revision) + 0 >= REVISION )); }
installed_packages() { rpm -qa --qf '%{NAME}.%{ARCH}\n' | sort -u; }
installed_version() {
  rpm -q --qf '%{VERSION}-%{RELEASE}\n' mutter 2>/dev/null | grep -v ' '
}

# Whether packages are being changed right now, by whichever program
is_busy() {
  [[ -e $RPM_LOCK ]] &&
    grep -qE "WRITE +[0-9-]+ [0-9a-f]+:[0-9a-f]+:$(stat -c %i "$RPM_LOCK") " /proc/locks
}

check_tools() {
  local tool
  [[ ! -e /run/ostree-booted ]] ||
    fail atomic "image-based systems such as Silverblue are not supported"
  for tool in dnf curl tar; do
    command -v "$tool" >/dev/null || fail tools "'$tool' not found"
  done
  ! is_busy || fail busy "another package installation is running"
}

# Only possible with Git, which may only be there after installing TOOLS
check_patch() {
  command -v git >/dev/null || return 0
  local source=$CACHE/source
  if [[ ! -d $source ]]; then
    mkdir "$source"
    tar -xf "$CACHE"/package/SOURCES/mutter-*.tar.* -C "$source" --strip-components=1
  fi
  (cd "$source" && GIT_CEILING_DIRECTORIES=$CACHE git apply --check "$PATCH") ||
    patch_does_not_fit
}

fetch_sources() {
  local version file status
  version=$(installed_version)
  version=${version%.fix[0-9]*}   # our own package
  file=mutter-$version.src.rpm
  # Fedora's build system also has versions that aren't the newest
  status=$(curl -sSL -o "$CACHE/$file" -w '%{http_code}' \
    "$KOJI/${version%-*}/${version##*-}/src/$file") ||
    fail download "could not download the source package"
  [[ $status != 404 ]] || fail packaging "no Fedora package found for Mutter $version"
  [[ $status == 200 ]] || fail download "could not download the source package ($status)"
  rpm --define "_topdir $CACHE/package" -i "$CACHE/$file" 2>/dev/null ||
    fail download "the source package is damaged"
  check_patch

  # Extend the official spec file instead of replacing it, so that whatever the
  # distribution does for this version is kept.
  cp "$PATCH" "$CACHE/package/SOURCES/"
  sed -i -E "
    s/^Release:([[:space:]]*)%autorelease[[:space:]]*$/Release:\1%{autorelease}/
    s/^(Release:.*[^[:space:]])[[:space:]]*$/\1.fix$REVISION\nProvides: $MARKER = $REVISION\nPatch9999: ${PATCH##*/}/
  " "$CACHE/package/SPECS/mutter.spec"
}

# dnf finds out itself what is missing
missing_build_deps() { printf '%s\n' "$CACHE/package/SPECS/mutter.spec"; }

build_packages() { # [RPMBUILD_OPTION...]
  check_patch
  rpmbuild -bb --define "_topdir $CACHE/package" --define 'debug_package %{nil}' \
    "$@" "$CACHE/package/SPECS/mutter.spec"
}

# Prints the built packages that replace installed ones
built_packages() {
  local file
  for file in "$CACHE"/package/RPMS/*/*.rpm; do
    if [[ -f $file ]] && rpm -q "$(rpm -qp --qf '%{NAME}' "$file")" >/dev/null; then
      printf '%s\n' "$file"
    fi
  done
}

extract_package() { # FILE DIRECTORY
  rpm2cpio "$1" | (cd "$2" && cpio -idm --quiet)
}

### Run as root ###

root_install_deps() { # SPEC_FILE
  dnf install -y --setopt=install_weak_deps=False "${TOOLS[@]}" &&
    dnf builddep -y --setopt=install_weak_deps=False "$1"
}

root_remove_deps() { # PACKAGE...
  dnf remove -y --no-autoremove "$@"
}

root_install_packages() { # FILE...
  if rpm -q "$(rpm -qp "$1")" >/dev/null; then
    dnf reinstall -y "$@"
  else
    dnf install -y "$@"
  fi
}

root_restore_packages() {
  local packages
  mapfile -t packages < <(rpm -qa --qf '%{NAME} %{SOURCERPM}\n' |
    awk '$2 ~ /^mutter-[0-9].*\.fix[0-9]+\.src\.rpm$/ { print $1 }')
  dnf distro-sync -y "${packages[@]}"
}

root_mark_installed() {
  install -Dm644 /dev/null "$INSTALLED_MARK"
}
