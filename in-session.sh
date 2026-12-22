#!/bin/bash
# in-session.sh <script.py> [args] — run one of Theme Toggle's scripts inside the logged-in
# XFCE session (borrows its display and D-Bus settings), e.g. over ssh:
#   ~/.local/share/theme-toggle/in-session.sh theme_toggle.py apply windows-xp dark
pid=$(pgrep -u "$USER" -n xfce4-session) || { echo "no XFCE session is running for $USER" >&2; exit 1; }
eval "$(tr "\0" "\n" < /proc/$pid/environ | grep -E "^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XDG_[A-Z_]+|XAUTHORITY|DESKTOP_SESSION)=" | sed "s/^/export /; s/=\(.*\)/=\"\1\"/")"
cd "$(dirname "$0")" && exec python3 "$@"
