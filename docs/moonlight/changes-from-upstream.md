# What changed from upstream FieldStation42

Based on upstream commit `7e9ed54`. Patched upstream files:

- `fs42/guide_tk.py`: runs the CRT guide (`guide_crt.py`) and falls back to the classic guide if it fails; safer queue read.
- `fs42/guide_builder.py`: each guide cell keeps its block (`_block.src`).
- `fs42/liquid_manager.py`: `rotate_by_time` for streaming channels.
- `fs42/station_player.py`: mpv script-opts use the cached yt-dlp and disable the idle OSC.

New files: `fs42/guide_crt.py`, everything under `moonlight/`, docs under `docs/moonlight/`.
