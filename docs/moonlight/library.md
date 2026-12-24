# Library

**This repository contains no media.** Put your own files under `~/fs42-lib/`:

```
~/fs42-lib/
  <show>/            NN - Episode Title.mp4  (plus optional .vtt)
  movies/            Movie Title.mp4
  ads/               commercials (any name)
  music/             music videos
  bump/              short bumpers between shows
```

- Use `NN - Title.mp4` so episodes sort in order. `moonlight/bin/ingest_ani.py <folder> <width>` adds the prefixes.
- No colons in file names.
- Make sure every file has an audio stream: `ffprobe -select_streams a -show_entries stream=codec_name <file>`.
- 4:3 screens: 16:9 files are shown letterboxed. To fill the screen, crop with ffmpeg (`-vf crop=ih*4/3:ih`) or use `"panscan": 1.0` in a channel conf.

## Names and descriptions in the guide

`fs42/guide_crt.py` maps a folder name to a display name in `SHOW_NAMES`. Episode descriptions live in `runtime/guide_desc.json` (keyed by file name without extension, or `yt:<id>`). The helper scripts `fix_titles.py` and `fill_wiki.py` (in the author's copy) fill these from TVmaze and Wikipedia; they need the show listed in their `SHOWS` tables.

The On Demand menu's per-show blurbs are in `runtime/show_info.json` (`{"<folder>": {"year": "...", "desc": "..."}}`) and movie years in `runtime/movie_years.json`. Neither is in git because they describe the author's library; the menu works without them.

## Channels

A channel is one JSON file in `confs/`. See upstream's documentation for every field. Moonlight examples are in `moonlight/confs/`: loop channels (`ads`, `music`), blank scheduled-show templates (`shows1`-`shows3`, `movies`), streaming cams (`parkcams`, `japan`), a web page (`weather`), and the executable channel (`ondemand`).
