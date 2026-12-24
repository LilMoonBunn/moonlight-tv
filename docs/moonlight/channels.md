# Channels and configuration

| File | Type | Purpose |
|---|---|---|
| `guide_channel.json` | guide | the TV Guide (patched: `fs42/guide_crt.py`) |
| `ondemand_channel.json` | executable | On Demand menu |
| `weather_channel.json` | web | ws4kp WeatherStar in a kiosk page |
| `parkcams`, `japan` | streaming | YouTube live cams with banners from `beach-extras.py` |
| `shows1`-`shows3`, `movies` | standard | blank templates: each hour names a library folder (`myshow_a` ...). Copy a file for more channels; add each folder to `SHOW_NAMES` in `guide_crt.py` |
| `ads`, `music` | loop | endless random loops |

Rules of thumb:
- `channel_number` lives in the conf. Numbers used by the remote (`OD`, `GUIDE`, `BEACH_CHANNELS`) are constants at the top of `fs42-remote.py`; the cam numbers also key `CHANNELS` in `beach-extras.py`.
- Rotations: in a standard conf each hour has `tags` and `sequence` naming a library folder; `names[int(h) % N]` style rotation is in the conf.
- Cams: `"rotate_by_time": true` (a small patch in `fs42/liquid_manager.py`) makes tune-in start at the cam the clock says.
- Fast cam flips: `yt-dlp-cached` answers mpv's lookups from `~/.cache/yt-cams`, refreshed every 45 minutes by `cam-url-refresh.service`. If cams go black: `rm -rf ~/.cache/yt-cams && systemctl --user restart cam-url-refresh`.
- Weekly schedule extension: `fs42-extend.timer`, Sundays 04:00.
