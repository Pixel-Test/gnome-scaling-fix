#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Checks what X11 clients see at several monitor scales. Starts a separate,
# headless Mutter with a virtual 4K monitor; the running session isn't touched.
#
# Usage: run.sh [MUTTER_BINARY]
set -euo pipefail

here=$(dirname "$(realpath "$0")")
export MUTTER=${1:-mutter}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export PROBE=$work/x11-probe
cc -O2 -Wall -Wextra -o "$PROBE" "$here/x11-probe.c" -lX11

run_scale() { # SCALE EXPECTED_SIZE
  local dir=$work/$1 out screen full window settled
  mkdir -p "$dir"/{run,config,cache,data}
  chmod 700 "$dir/run"
  # shellcheck disable=SC2016
  out=$(env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY \
    XDG_RUNTIME_DIR="$dir/run" XDG_CONFIG_HOME="$dir/config" \
    XDG_CACHE_HOME="$dir/cache" XDG_DATA_HOME="$dir/data" \
    GSETTINGS_BACKEND=memory GTK_A11Y=none NO_AT_BRIDGE=1 SCALE="$1" \
    timeout 60 dbus-run-session -- "$MUTTER" --headless \
      --virtual-monitor 3840x2160 -- bash -c '
        connector=$(gdctl show | grep -oE "Meta-[0-9]+" | head -1)
        gdctl set --logical-monitor --primary --scale "$SCALE" \
          --monitor "$connector" && sleep 1 && "$PROBE"' 2>"$dir/log") || {
    echo "FAIL  $1: could not run (see below)"; tail -15 "$dir/log"; return 1; }

  screen=$(awk '$1 == "screen" { print $2 }' <<<"$out")
  full=$(awk '$1 == "fullscreen" { print $2 }' <<<"$out")
  window=$(awk '$1 == "window" { print $2 }' <<<"$out")
  settled=$(awk '$1 == "settled" { print $2 }' <<<"$out")
  if [[ $screen == "$2" && $full == "$2" && -n $window && $window == "$settled" ]] &&
     ! grep -qE 'CRITICAL|assertion' "$dir/log"; then
    printf 'ok    '
  else
    printf 'FAIL  '
  fi
  printf '%-19s screen=%s fullscreen=%s window=%s settled=%s\n' \
    "$1" "$screen" "$full" "$window" "$settled"
  grep -E 'CRITICAL|assertion' "$dir/log" || true
}

scales=(1 1.25 1.3333333730697632 1.5 1.6666666269302368 1.75 2 2.5 3)
max_jobs=3
for scale in "${scales[@]}"; do
  while (( $(jobs -rp | wc -l) >= max_jobs )); do wait -n || true; done
  run_scale "$scale" 3840x2160 >"$work/result-$scale" &
done
wait || true

for scale in "${scales[@]}"; do cat "$work/result-$scale"; done
! grep -q '^FAIL' "$work"/result-*
