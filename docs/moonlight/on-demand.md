# On Demand (channel 2)

An `executable` channel: FieldStation42 stops its own player and runs `moonlight/bin/ondemand.py`, a fullscreen Tk window that draws an 800x600 menu with Pillow (re-using the guide's look from `guide_crt.py`).

Home screen: All Movies A-Z, Anime, All Shows A-Z, Live Action, Recently Watched, Indie Shows, Surprise Me, Random Movie. Anime and Live Action open a Series | Movies split. Show lists page with "More" markers; episode lists show aligned numbers. The blue info bar shows the title, year and episode count.

Playback launches mpv paused, shows a LOADING screen for at least 2.5 s, then a 5-second semi-transparent CONTROLS box (OK pause/play, Left/Right seek 10 s, Up/Down seek 60 s, Back returns to the menu). Button presses flash green text. Volume changes show the same bar as other channels.

Plumbing:
- The remote detects the app through `runtime/od.pid` and appends button words to `runtime/od.cmd`.
- History is `runtime/od_history.json`.
- The process is loaded when you tune in; after editing `ondemand.py` flip to another channel and back.
- Test a render without a TV: `env/bin/python3 ~/.local/bin/ondemand.py --png out.png <step indexes>`.
- Live Action movies come from the optional `~/fs42-lib/movies_live` folder.
