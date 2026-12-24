# Moonlight TV

**A fork of [FieldStation42](https://github.com/shane-mason/FieldStation42) that turns a small PC and an old CRT into an early-2000s cable box**: a TV-guide channel, weather, live cams, anime, movies, ads, a music channel, and an **On Demand** menu, all driven by a Bluetooth remote.

> This repository contains **software and configuration only**. It does not contain, and never will contain, any episodes, movies, ads or music. You supply your own library (see [docs/moonlight/library.md](docs/moonlight/library.md)).

Moonlight TV adds the following on top of upstream FieldStation42. Everything upstream still works; the changes are small patches plus a `moonlight/` overlay.

## About this project

Hi! I've never written code before. What I do love is rescuing old tech that would otherwise be thrown away. The mini PC running this was **free**, and the CRT TV cost me **$25**. I wanted to relive cable TV the way I remember it: flipping channels, a TV guide scrolling by, weather on the 8s, commercials, and nothing to decide. So I built it.

I made this together with an AI assistant (Claude), which wrote and debugged the code while I described what I wanted and tested it on my TV. That is also why this is a hobby project, not polished software: it works great on my box, and some rough edges are likely on yours.

**Please use it, copy it, change it, and share it.** If you like it, I'd love to hear about your build.

### Thank you

A huge thank-you to **Shane Mason**, the creator of [FieldStation42](https://github.com/shane-mason/FieldStation42). All of the hard parts (the scheduler, the channel engine, the player) are his work. Moonlight TV is a layer of customizations on top of it, and none of this would exist without his project. Go give it a star.

## What you get

| Channel | What it is |
|---|---|
| **1 Guide** | A custom TV Guide (`fs42/guide_crt.py`): scrolling channel list, time grid, live preview window, episode names and descriptions, an on-screen volume pop-up. Drawn at 800x600 for a 4:3 CRT. |
| **2 On Demand** | A menu (`moonlight/bin/ondemand.py`) to play any show, episode or movie you own except the ads. See [docs/moonlight/on-demand.md](docs/moonlight/on-demand.md). |
| **3 Weather** | WeatherStar 4000+ ([ws4kp](https://github.com/netbymatt/ws4kp)) in a kiosk window. |
| **10 Nat Cam, 11 Japan** | Live-cam channels (US national parks, Japanese cities) with time-of-day banners, local weather, sunrise and sunset lines, music, and a colour-bars "tuning" screen. Fast channel flips thanks to a cached YouTube URL resolver. |
| **5, 6, 7 (Shows1-3)** | Blank scheduled-show channels: each hour plays a folder you name in the conf. Make as many as you like. |
| **8 Ads, 9 Movies, 12 Music** | An ad loop (ready to use once you add commercials), a movie channel, and a music-video loop. |

The channel numbers above are the author's layout; they are just `channel_number` values in `moonlight/confs/*.json`, so rearrange freely.

Also included: a remote-control daemon, a screen-fit script for CRTs, HDMI audio auto-selection, weekly schedule extension, and helper scripts for building a library.

## Documentation

- [Hardware](docs/moonlight/hardware.md): the mini PC, display chain and remote this was built on
- [Install](docs/moonlight/install.md): from a fresh Ubuntu install to a working box
- [Remote control](docs/moonlight/remote.md): key codes, behaviour, how to add or remap buttons
- [Channels and config](docs/moonlight/channels.md): how channels, rotations, ads and cams are configured
- [Library](docs/moonlight/library.md): the folder layout you need to provide, naming, descriptions
- [On Demand menu](docs/moonlight/on-demand.md)
- [Troubleshooting](docs/moonlight/troubleshooting.md)
- [What changed from upstream](docs/moonlight/changes-from-upstream.md)

## Quick start

```bash
git clone <this repo> ~/FieldStation42
cd ~/FieldStation42
# follow upstream's install (install.sh), then:
bash moonlight/install.sh          # add --enable to turn the services on
```

Then add your own videos, edit the channel files in `confs/`, build the catalog and schedule, and restart. The full walkthrough is in [docs/moonlight/install.md](docs/moonlight/install.md).

## License and credits

FieldStation42 is by Shane Mason and is licensed under the Mozilla Public License 2.0. This fork keeps that license; modified upstream files stay under MPL-2.0 and the new files in this repository are offered under the same license. See `LICENSE`.

The weather channel uses [ws4kp](https://github.com/netbymatt/ws4kp). Episode data in the helper scripts comes from [TVmaze](https://www.tvmaze.com/api) and Wikipedia. Downloading helpers wrap [ani-cli](https://github.com/pystardust/ani-cli) and [yt-dlp](https://github.com/yt-dlp/yt-dlp); respect the terms of any service you use them with and only download what you have the right to. Music on the Japan channel in the author's build was Creative Commons licensed; bring your own.
