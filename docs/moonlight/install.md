# Install

## The easy way

On Ubuntu, Debian or Linux Mint (a fresh install with a desktop is best; XFCE is what this was built on):

```bash
git clone https://github.com/LilMoonBunn/moonlight-tv ~/FieldStation42
cd ~/FieldStation42
bash setup.sh --crt          # --crt only if the screen is a 4:3 CRT
```

`setup.sh` does everything: installs packages, FieldStation42's Python environment, yt-dlp (for live cams), the weather container, the Moonlight scripts and services, and builds the schedule. It asks for your weather location (or pass `--weather-zip 32827 --weather-lat 28.43 --weather-lon -81.30`). It is safe to run again; it never overwrites your channel files or videos. `bash setup.sh --help` lists every option.

Afterwards **log out and back in** (or reboot) so the new permissions and background services start.

### What works right away, with no videos
Channel 1 Guide, 2 On Demand (empty until you add shows), 3 Weather, 10 national park cams, 11 Japan cams.

### Adding your own channels
1. Put videos in folders under `~/fs42-lib/` (see [library.md](library.md)).
2. Run `bash ~/FieldStation42/moonlight/install.sh`. A show, movie, ad or music channel is switched on once its folder has videos.
3. Edit the channel file in `confs/` (e.g. `shows1_channel.json`): replace `myshow_a`, `myshow_b`, `myshow_c` with your folder names, and add each folder to `SHOW_NAMES` in `fs42/guide_crt.py`.
4. Rebuild: `cd ~/FieldStation42 && . env/bin/activate && python3 station_42.py -r --skip_chapter_scan && python3 station_42.py -a`, then `systemctl --user restart fs42.service`.

## Checklist: things that are specific to your setup

| Item | Where | Default |
|---|---|---|
| Weather location | `bash setup.sh` question, or `confs/weather_channel.json` | New York |
| CRT overscan margins | `~/.local/bin/crt-screen.sh LEFT RIGHT TOP BOTTOM` (pixels) | none |
| Screen size | `crt-screen.sh` and `W,H` in `guide_crt.py` | 800x600 |
| Remote buttons | [remote.md](remote.md); check `journalctl --user -u fs42-remote` | key codes in `fs42-remote.py` |
| Channel numbers | `channel_number` in each conf, plus `OD`, `GUIDE`, `BEACH_CHANNELS` in `fs42-remote.py` | see MOONLIGHT.md |
| Dead cam streams | cam ids in `beach-extras.py` and the cam confs | replace dead YouTube live ids |

## The manual way (other distros)

Install `mpv ffmpeg python3-venv python3-pil python3-pil.imagetk python3-tk docker`, run FieldStation42's own `bash install.sh`, create a yt-dlp venv at `~/yt-env`, run `bash moonlight/install.sh [--crt] [--weather]`, then build the schedule as above.

## Back up

Keep a copy of `runtime/guide_desc.json` (episode descriptions) and `runtime/show_info.json` (On Demand blurbs); they are not in git.
