#!/bin/bash
# Run at XFCE login: fix the screen, then start the player, audio and remote services.
# The screen fit can be undone while the desktop settles after login, so it is applied
# twice before the player starts, and a short guard re-applies it if it ever reverts.
export DISPLAY=${DISPLAY:-:0}

fit_reverted() {   # true only when the connected output clearly reports the identity matrix
  local out
  out=$(xrandr 2>/dev/null | awk '/ connected/{print $1; exit}')
  [ -n "$out" ] || return 1
  [ "$(xrandr --verbose 2>/dev/null | awk -v o="$out" '/^[A-Za-z0-9-]+ (connected|disconnected)/{cur=$1} cur==o && /Transform:/{print $2; exit}')" = "1.000000" ]
}

~/.local/bin/crt-screen.sh
sleep 4
~/.local/bin/crt-screen.sh
xset s off -dpms s noblank
systemctl --user import-environment DISPLAY XAUTHORITY DBUS_SESSION_BUS_ADDRESS XDG_CURRENT_DESKTOP
systemctl --user stop xfce-crt.target 2>/dev/null
systemctl --user start xfce-crt.target

# guard: for the first two minutes, re-apply the fit if it reverts (and restart the player once)
(
  fixed=0
  for _ in $(seq 1 24); do
    sleep 5
    if fit_reverted; then
      ~/.local/bin/crt-screen.sh
      if [ "$fixed" = 0 ]; then sleep 2; systemctl --user restart fs42.service; fixed=1; fi
    fi
  done
) >/dev/null 2>&1 &
