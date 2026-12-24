# Remote control

`moonlight/bin/fs42-remote.py` (service `fs42-remote.service`) reads key events straight from `/dev/input/event*`, so any remote or keyboard that produces key events works. The author's remote is a **RUPA G60S PRO** (see [hardware.md](hardware.md)). **Do not run the script by hand, even with `--help`**: it starts a second handler. Use `journalctl --user -u fs42-remote -f` to watch it.

| Button | Linux code | Normal channel | Guide | On Demand |
|---|---|---|---|---|
| Up / Down | 103 / 108 | next / previous channel | move selection | move |
| Left / Right | 105 / 106 | (nothing) | browse time | back / seek |
| OK | 28, 96, 352, 353, 272 | (nothing) | tune the channel | select |
| Back | 158 and 273 (right click) | show the guide | previous channel | go back |
| Volume +/-, Mute | 115 / 114 / 113 | PipeWire volume (`wpctl`) with an on-screen bar | same bar | same bar |

Notes:
- Some remotes send Back as a right mouse click (code 273); both are handled.
- If a button does nothing, look for `unhandled key N` lines in the journal and add `N` to the constants at the top of the script.
- Volume is changed with `wpctl` on the default sink; the on-screen bar is drawn with an mpv overlay on normal channels, and the guide and On Demand draw their own from `runtime/guide.vol`.
- The remote talks to the other parts through small files and sockets in `~/FieldStation42/runtime/` (`guide.cmd`, `guide.sel`, `guide.last`, `od.cmd`, `od.pid`, `channel.socket`).
- `BEACH_CHANNELS` at the top is the set of cam channel numbers (they get banners and special handling).
