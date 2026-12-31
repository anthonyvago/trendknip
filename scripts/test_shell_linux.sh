#!/usr/bin/env bash
# End-to-end test of the desktop shell on Linux, without a screen: start, close,
# crash, and replace the app, and check that nothing keeps running.
#
#   (cd backend && uv sync --frozen) && (cd src-tauri && cargo build)
#   scripts/test_shell_linux.sh [program]
#   scripts/test_shell_linux.sh --close program   # asking before the app closes
#
# Needs: xvfb openbox wmctrl dbus. Linux itself is not a supported platform.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ "${1:-}" = --update ]; then # from test_update.sh
  test=("$ROOT/scripts/update_test.py" "${@:2}")
elif [ "${1:-}" = --close ]; then # with a program from test_update.sh
  test=("$ROOT/scripts/tests/close_linux.py" "$2")
else
  PROGRAM="${1:-$ROOT/src-tauri/target/debug/trendknip}"
  [ -x "$PROGRAM" ] || { echo "ERROR: $PROGRAM does not exist; run cargo build." >&2; exit 1; }
  test=("$ROOT/scripts/tests/shell_linux.py" "$PROGRAM")
fi

for tool in Xvfb openbox wmctrl dbus-run-session; do
  command -v "$tool" >/dev/null || { echo "ERROR: $tool is not installed." >&2; exit 1; }
done

pids=()
# shellcheck disable=SC2317,SC2329  # called by the trap
cleanup() { [ "${#pids[@]}" -eq 0 ] || kill "${pids[@]}" 2>/dev/null || true; }
trap cleanup EXIT

# Xvfb picks a free display number itself and reports it through the pipe.
exec 3< <(exec Xvfb -displayfd 1 -screen 0 1280x820x24 -nolisten tcp 2>/dev/null)
pids+=("$!")
read -r -t 20 -u 3 display || { echo "ERROR: Xvfb did not start." >&2; exit 1; }
export DISPLAY=":$display"
export LIBGL_ALWAYS_SOFTWARE=1 WEBKIT_DISABLE_COMPOSITING_MODE=1

# Closing a window is a request to the window manager, so there has to be one.
openbox >/dev/null 2>&1 &
pids+=("$!")

# A private session bus: the single-instance check of the app uses it. Services
# started by the bus complain about the missing desktop, so only our output is shown.
# shellcheck disable=SC2016  # expanded by the inner shell
dbus-run-session -- sh -c 'exec python3 "$@" 2>&3 3>&-' sh \
  "${test[@]}" 3>&2 2>/dev/null
