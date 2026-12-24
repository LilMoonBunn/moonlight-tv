#!/bin/bash
# Moonlight TV overlay installer (setup.sh in the repo root calls this; you can also run it alone, any time).
# It copies scripts and services, and installs only the channels that can work on your machine:
#   always: Guide, On Demand, National Park cams, Japan cams
#   with --weather: Weather (needs the ws4kp container, which setup.sh starts)
#   a content channel (Ads, Music, Movies, Shows1-3) only once its video folder exists and has files
# It never overwrites a channel file you already have, and never touches your videos.
#   --crt       also install the CRT screen-fit login script and the HDMI audio helper
#   --weather   install the Weather channel (uses WEATHER_ZIP / WEATHER_LAT / WEATHER_LON, default New York)
set -e
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/.." && pwd)"
CRT=0; WEATHER=0
for a in "$@"; do case "$a" in --crt) CRT=1;; --weather) WEATHER=1;; esac; done
export WEATHER_ZIP="${WEATHER_ZIP:-10001}" WEATHER_LAT="${WEATHER_LAT:-40.7506}" WEATHER_LON="${WEATHER_LON:--73.9971}"

mkdir -p ~/.local/bin ~/.config/systemd/user ~/.config/mpv ~/.config/autostart "$root/confs" "$root/runtime"
sub() { sed -e "s#__HOME__#$HOME#g" -e "s#__WEATHER_ZIP__#$WEATHER_ZIP#g" -e "s#__WEATHER_LAT__#$WEATHER_LAT#g" -e "s#__WEATHER_LON__#$WEATHER_LON#g" "$1" > "$2"; }

for f in "$here"/bin/*; do sub "$f" ~/.local/bin/"$(basename "$f")"; chmod +x ~/.local/bin/"$(basename "$f")"; done
cp "$here"/systemd/* ~/.config/systemd/user/
# the CRT-only pieces
if [ $CRT = 1 ]; then cp "$here"/autostart/* ~/.config/autostart/; else rm -f ~/.config/systemd/user/hdmi-audio.service ~/.config/systemd/user/xfce-crt.target; fi
if [ -e ~/.config/mpv/mpv.conf ] && ! cmp -s "$here/config/mpv.conf" ~/.config/mpv/mpv.conf; then cp ~/.config/mpv/mpv.conf ~/.config/mpv/mpv.conf.bak; fi
sub "$here"/config/mpv.conf ~/.config/mpv/mpv.conf
cp -n "$here"/assets/*.png "$root/runtime/"

LIB="$HOME/fs42-lib"
has_videos() { [ -d "$1" ] && [ -n "$(find "$1" -maxdepth 2 -type f \( -iname '*.mp4' -o -iname '*.mkv' -o -iname '*.webm' -o -iname '*.avi' -o -iname '*.mov' \) -print -quit 2>/dev/null)" ]; }
ready() {   # does this channel file have what it needs?
  python3 - "$1" "$LIB" <<'PY'
import json, os, sys, glob
c = json.load(open(sys.argv[1]))["station_conf"]; lib = sys.argv[2]
vid = (".mp4", ".mkv", ".webm", ".avi", ".mov")
def has(d):
    return os.path.isdir(d) and any(f.lower().endswith(vid) for _, _, fs in os.walk(d) for f in fs)
t = c.get("network_type")
if t == "loop": sys.exit(0 if has(c["content_dir"]) else 1)
if t == "standard":
    tags = {s["tags"] for k in ("monday",) for s in c.get(k, {}).values() if isinstance(s, dict) and s.get("tags")}
    sys.exit(0 if any(has(os.path.join(c["content_dir"], x)) for x in tags) else 1)
sys.exit(0)
PY
}
installed=""; skipped=""
for f in "$here"/confs/*.json; do
  n="$(basename "$f")"; dest="$root/confs/$n"
  if [ "$n" = main_config.json ]; then [ -e "$dest" ] || sub "$f" "$dest"; continue; fi
  case "$n" in weather_channel.json) [ $WEATHER = 1 ] || { skipped="$skipped $n(weather off)"; continue; };; esac
  [ -e "$dest" ] && { echo "keeping your existing $n"; continue; }
  sub "$f" "$dest.tmp"
  if ready "$dest.tmp" 2>/dev/null; then mv "$dest.tmp" "$dest"; installed="$installed $n"
  else rm -f "$dest.tmp"; skipped="$skipped $n"; fi
done
echo "channels installed:$installed"
[ -n "$skipped" ] && echo "channels waiting for videos (add videos to ~/fs42-lib, then run this script again):$skipped"
true
