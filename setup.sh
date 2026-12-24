#!/usr/bin/env bash
# Moonlight TV: one-script setup for Ubuntu / Debian (and derivatives).
#
#   git clone https://github.com/LilMoonBunn/moonlight-tv ~/FieldStation42
#   cd ~/FieldStation42 && bash setup.sh
#
# Options:
#   --yes             do not ask questions (use defaults / the flags below)
#   --crt             this is a 4:3 CRT box: fit the screen to 800x600 at login and pick the HDMI audio port
#   --no-docker       skip the WeatherStar weather channel
#   --no-services     copy everything but do not enable the background services (used for testing)
#   --weather-zip ZIP --weather-lat LAT --weather-lon LON    location for the weather channel
#
# It is safe to run again: it never overwrites your channel files or your videos.
set -e
cd "$(cd "$(dirname "$0")" && pwd)"
ROOT="$PWD"

YES=0; CRT=0; DOCKER=1; SERVICES=1; ZIP="10001"; LAT="40.7506"; LON="-73.9971"
while [ $# -gt 0 ]; do case "$1" in
  --yes) YES=1;; --crt) CRT=1;; --no-docker) DOCKER=0;; --no-services) SERVICES=0;;
  --weather-zip) ZIP="$2"; shift;; --weather-lat) LAT="$2"; shift;; --weather-lon) LON="$2"; shift;;
  -h|--help) sed -n 2,16p "$0"; exit 0;;
  *) echo "unknown option $1"; exit 1;; esac; shift; done

say()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m[x] %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" = 0 ] && die "Run this as your normal user (not root, not sudo). It asks for sudo when needed."
command -v apt-get >/dev/null || die "This script needs an apt-based system (Ubuntu, Debian, Mint...). See docs/moonlight/install.md for other systems."
[ "$ROOT" = "$HOME/FieldStation42" ] || warn "This repository is in $ROOT. The helper scripts expect ~/FieldStation42; move or clone it there if something cannot find it."

if [ $YES = 0 ]; then
  echo "Moonlight TV setup will install packages (sudo), a Python environment, and the Moonlight scripts."
  read -r -p "Continue? [Y/n] " a; case "$a" in n|N) exit 0;; esac
  if [ $DOCKER = 1 ]; then
    read -r -p "Weather channel location, ZIP code (Enter for New York 10001): " z
    if [ -n "$z" ]; then
      ZIP="$z"
      read -r -p "  latitude  (for example 28.43): " LAT; read -r -p "  longitude (for example -81.30): " LON
      [ -n "$LAT" ] && [ -n "$LON" ] || { warn "no coordinates given, using New York"; ZIP=10001; LAT=40.7506; LON=-73.9971; }
    fi
  fi
fi

say "1/6 Installing system packages"
PKGS="mpv ffmpeg git curl python3 python3-venv python3-pip python3-pil python3-pil.imagetk python3-tk x11-xserver-utils"
[ $SERVICES = 1 ] && PKGS="$PKGS pipewire-pulse wireplumber pulseaudio-utils"
[ $DOCKER = 1 ] && PKGS="$PKGS docker.io"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $PKGS
sudo usermod -aG input "$USER" 2>/dev/null || true
[ $DOCKER = 1 ] && sudo usermod -aG docker "$USER" 2>/dev/null || true

say "2/6 Installing FieldStation42 (Python environment)"
if [ ! -x env/bin/python3 ]; then
  python3 -m venv env && . env/bin/activate     # also covers containers, where upstream's installer skips the venv
  echo | bash install.sh >/tmp/fs42-install.log 2>&1 || { tail -20 /tmp/fs42-install.log; die "FieldStation42 install failed (full log: /tmp/fs42-install.log)"; }
fi
[ -x env/bin/python3 ] || die "env/bin/python3 is missing after install (see /tmp/fs42-install.log)"
env/bin/python3 -c "import PIL, tkinter" 2>/dev/null || true
# the system Pillow/Tk are used by the guide, which runs under the venv: make them visible if the venv lacks them
env/bin/python3 -c "import PIL.ImageTk, tkinter" 2>/dev/null || env/bin/pip install -q pillow

say "3/6 Installing yt-dlp (live cams)"
[ -x ~/yt-env/bin/yt-dlp ] || { python3 -m venv ~/yt-env && ~/yt-env/bin/pip install -q -U yt-dlp; }

say "4/6 Weather channel"
WEATHER=0
if [ $DOCKER = 1 ]; then
  if sudo docker ps -a --format '{{.Names}}' | grep -qx ws4kp; then WEATHER=1
  elif sudo docker run -d --name ws4kp --restart unless-stopped -p 8080:8080 ghcr.io/netbymatt/ws4kp >/dev/null 2>&1; then WEATHER=1
  else warn "Could not start the weather container; the Weather channel is skipped (you can run setup again later)."; fi
else echo "skipped (--no-docker)"; fi

say "5/6 Installing the Moonlight scripts and starter channels"
ARGS=""; [ $CRT = 1 ] && ARGS="$ARGS --crt"; [ $WEATHER = 1 ] && ARGS="$ARGS --weather"
WEATHER_ZIP="$ZIP" WEATHER_LAT="$LAT" WEATHER_LON="$LON" bash moonlight/install.sh $ARGS

say "6/6 Building the channel catalog and schedule"
. env/bin/activate
python3 station_42.py -r --skip_chapter_scan >/tmp/fs42-catalog.log 2>&1 || warn "catalog build reported problems (see /tmp/fs42-catalog.log); fine if you have no videos yet"
python3 station_42.py -a >/tmp/fs42-schedule.log 2>&1 || warn "schedule build reported problems (see /tmp/fs42-schedule.log); fine if you have no videos yet"

if [ $SERVICES = 1 ]; then
  systemctl --user daemon-reload
  UNITS="fs42.service fs42-remote.service beach-extras.service cam-url-refresh.service fs42-extend.timer"
  [ $CRT = 1 ] && UNITS="$UNITS hdmi-audio.service"
  systemctl --user enable $UNITS >/dev/null 2>&1 || warn "could not enable some services (are you logged in to a desktop session?)"
fi

cat <<MSG

Done. What happens next:
  1. Log out and back in (or reboot) so the new groups and services take effect.
  2. Start your desktop session. The guide (channel 1), On Demand (2), Weather (3) and the live-cam channels start on their own.
  3. Add your own videos: see docs/moonlight/library.md, then re-run "bash moonlight/install.sh" to add show channels.
Start here: README.md and docs/moonlight/install.md
MSG
