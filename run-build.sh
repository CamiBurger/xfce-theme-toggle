#!/bin/bash
# Run build_themes.py inside the logged-in desktop session (for use over ssh).
eval "$(tr "\0" "\n" < /proc/$(pgrep -u "$USER" -n xfce4-session)/environ | grep -E "^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XDG_[A-Z_]+|XAUTHORITY|DESKTOP_SESSION)=" | sed "s/^/export /; s/=\(.*\)/=\"\1\"/")"
cd ~/.local/share/theme-toggle && exec python3 build_themes.py "$@" 2>&1 | grep -v -e PyGIWarning -e "gi.require_version\|from gi.repository"
