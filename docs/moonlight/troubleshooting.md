# Troubleshooting

- **Black screen / "file doesn't exist"**: restart `fs42.service` after rebuilding schedules or renaming files.
- **"LiquidLoopBlock requires content"**: a loop channel needs its catalog built first (`station_42.py -r <Net> --skip_chapter_scan`, then `-a <Net>`).
- **A button does nothing**: `journalctl --user -u fs42-remote -f`, look for `unhandled key N`.
- **No sound**: check `hdmi-audio.sh` card id; `wpctl status`.
- **Picture cut off on the CRT**: `~/.local/bin/crt-screen.sh L R T B`.
- **Cams show "technical difficulties"**: the YouTube live id changed; update the id.
- **Edited the guide or On Demand and nothing changed**: the guide lives inside the player (restart `fs42.service`); On Demand loads when you tune in (flip away and back).
- **Executable channels** never write `play_status.socket`, which is why the remote checks `runtime/od.pid`.
