#!/usr/bin/env python3
"""G60S PRO remote -> FieldStation42: up/down change channel, back toggles the TV guide."""
import glob, json, os, select, socket, struct, subprocess, sys, threading, time
BASE = os.path.expanduser("~/FieldStation42/runtime")
GUIDE = 1
OD = 2   # On Demand menu: buttons go to runtime/od.cmd
KEY_UP, KEY_DOWN, KEY_BACK = 103, 108, 158
BTN_RIGHT = 273   # the remote's Back button can arrive as a right mouse click
KEY_MUTE, KEY_VOLDOWN, KEY_VOLUP = 113, 114, 115
OK_KEYS = (28, 96, 352, 353, 272)
KEY_LEFT, KEY_RIGHT = 105, 106
KEY_OK = 28
SINK = "@DEFAULT_AUDIO_SINK@"

def wp(*a):
    subprocess.run(["wpctl", *a], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

STEP = "10%"
_hide = None

_mpv = None

_lock = threading.Lock()

def mpv_cmd(*cmd):
    with _lock:
        _mpv_cmd(*cmd)

def _mpv_cmd(*cmd):
    # mpv drops an overlay when the connection that made it closes, so keep one open
    global _mpv
    for _ in range(2):
        try:
            if _mpv is None:
                _mpv = socket.socket(socket.AF_UNIX); _mpv.settimeout(1)
                _mpv.connect(f"{BASE}/mpv.socket")
            _mpv.setblocking(False)
            try:
                while _mpv.recv(65536):
                    pass
            except BlockingIOError:
                pass
            except OSError:
                raise
            _mpv.settimeout(1)
            _mpv.sendall((json.dumps({"command": list(cmd)}) + "\n").encode())
            return
        except Exception:
            try:
                _mpv.close()
            except Exception:
                pass
            _mpv = None

def volume_state():
    try:
        out = subprocess.run(["wpctl", "get-volume", SINK], capture_output=True, text=True).stdout
        return float(out.split()[1]), "MUTED" in out
    except Exception:
        return 1.0, False

def show_volume():
    global _hide
    vol, muted = volume_state()
    X, Y, W, H = 70, 486, 440, 34          # bar box position and size (800x600 screen)
    fill = 0 if muted else int(round(W * min(vol, 1.0)))
    label = "MUTE" if muted else "VOLUME"
    box = lambda c, b: ("{\\an7\\pos(%d,%d)\\p1\\1a&HFF&\\bord%d\\3c&H%s&\\shad0}m 0 0 l %d 0 %d %d 0 %d{\\p0}" % (X, Y, b, c, W, W, H, H))
    parts = [
        "{\\an1\\pos(%d,%d)\\fnDejaVu Sans Mono\\b1\\fs34\\bord3\\shad0\\1c&HFFFFFF&\\3c&H000000&}%s" % (X, Y - 8, label),
        box("000000", 7),
        box("FFFFFF", 3),
    ]
    if fill:
        parts.append("{\\an7\\pos(%d,%d)\\p1\\1c&H00FF00&\\bord0\\shad0}m 0 0 l %d 0 %d %d 0 %d{\\p0}" % (X, Y, fill, fill, H, H))
    try:   # the TV guide is its own window on top of mpv, so it draws its own bar from this file
        tmp = BASE + "/guide.vol.tmp"
        open(tmp, "w").write(json.dumps({"t": time.time(), "vol": min(vol, 1.0), "muted": bool(muted)}))
        os.replace(tmp, BASE + "/guide.vol")
    except Exception:
        pass
    if od_active():   # the On Demand player draws its own bar from guide.vol
        return
    mpv_cmd("osd-overlay", 9, "ass-events", "\\N".join(parts) if False else "\n".join(parts), 800, 600)
    if _hide: _hide.cancel()
    _hide = threading.Timer(2.5, lambda: mpv_cmd("osd-overlay", 9, "none", "", 800, 600))
    _hide.daemon = True; _hide.start()
FMT = "llHHi"; SIZE = struct.calcsize(FMT)
last_channel = 3

def current_channel():
    try:
        with open(f"{BASE}/play_status.socket") as f:
            return int(json.load(f)["channel_number"])
    except Exception:
        return None

BEACH_CHANNELS = {10, 11}
COVER_ASS = "{\\an7\\pos(0,0)\\p1\\1c&H000000&\\bord0\\shad0}m 0 0 l 800 0 800 600 0 600{\\p0}"

def mpv_get(name):
    try:
        c = socket.socket(socket.AF_UNIX); c.settimeout(1); c.connect(f"{BASE}/mpv.socket")
        c.sendall((json.dumps({"command": ["get_property", name]}) + "\n").encode())
        r = json.loads(c.recv(65536).split(b"\n")[0]); c.close()
        return r.get("data") if r.get("error") == "success" else None
    except Exception:
        return None

def send(cmd):
    # leaving a beach channel: drop its banners right now instead of waiting for play_status to change
    cur = current_channel()
    if cur in BEACH_CHANNELS and cmd.get("command") in ("up", "down", "direct"):
        open(f"{BASE}/beach.suppress", "w").write(str(cur))
        mpv_cmd("osd-overlay", 7, "none", "", 800, 600)
        # the old cam's last frame would stay frozen while the next channel loads; black it out until the new video is up
        open(f"{BASE}/beach.cover", "w").write(json.dumps({"t": time.time(), "path": mpv_get("path")}))
        # beach-extras draws the cover itself (it must own the overlay to be able to remove it)
    with open(f"{BASE}/channel.socket", "w") as f:
        f.write(json.dumps(cmd))

def od_active():
    # On Demand is an executable channel, so play_status never names it: ask its pid file instead
    try:
        return os.path.exists("/proc/%d" % int(open(f"{BASE}/od.pid").read().strip()))
    except Exception:
        return False

def guide_cmd(word):
    with open(f"{BASE}/guide.cmd", "a") as f:
        f.write(word + "\n")

def handle(code):
    global last_channel
    if od_active() and code not in (KEY_VOLUP, KEY_VOLDOWN, KEY_MUTE):
        word = {KEY_UP: "up", KEY_DOWN: "down", KEY_LEFT: "left", KEY_RIGHT: "right", KEY_BACK: "back", BTN_RIGHT: "back"}.get(code)
        if word is None and code in OK_KEYS:
            word = "ok"
        if word:
            with open(f"{BASE}/od.cmd", "a") as f:
                f.write(word + "\n")
        return
    if code in (KEY_LEFT, KEY_RIGHT):
        if current_channel() == GUIDE:
            guide_cmd("left" if code == KEY_LEFT else "right")
        return
    if code in OK_KEYS:
        if current_channel() == GUIDE:
            try:
                target = int(open(f"{BASE}/guide.sel").read().strip())
            except Exception:
                return
            if target != GUIDE:
                send({"command": "direct", "channel": target})
        return
    if code == KEY_VOLUP:
        wp("set-mute", SINK, "0"); wp("set-volume", "-l", "1.0", SINK, STEP + "+"); show_volume()
    elif code == KEY_VOLDOWN:
        wp("set-volume", SINK, STEP + "-"); show_volume()
    elif code == KEY_MUTE:
        wp("set-mute", SINK, "toggle"); show_volume()
    elif code == KEY_UP:
        if current_channel() == GUIDE:
            guide_cmd("up")
        else:
            send({"command": "up"})
    elif code == KEY_DOWN:
        if current_channel() == GUIDE:
            guide_cmd("down")
        else:
            send({"command": "down"})
    elif code in (KEY_BACK, BTN_RIGHT):
        now = current_channel()
        if now == GUIDE:
            try:
                tgt = int(open(f"{BASE}/guide.last").read().strip())
            except Exception:
                tgt = last_channel
            send({"command": "direct", "channel": tgt if tgt != GUIDE else last_channel})
        else:
            if now is not None:
                last_channel = now
                with open(f"{BASE}/guide.last", "w") as f:
                    f.write(str(now))
            send({"command": "direct", "channel": GUIDE})


HOLD_DELAY, HOLD_RATE, HOLD_MAX = 0.4, 0.2, 6.0
_holds = {}

def hold_start(code):
    hold_stop(code)                      # never run two repeaters for one key
    ev = threading.Event(); _holds[code] = ev
    handle(code)
    def run():
        if ev.wait(HOLD_DELAY):
            return
        t0 = time.time()
        while not ev.is_set() and time.time() - t0 < HOLD_MAX:
            handle(code)
            ev.wait(HOLD_RATE)
    threading.Thread(target=run, daemon=True).start()

def hold_stop(code):
    ev = _holds.pop(code, None)
    if ev:
        ev.set()


_chide = None

def show_channel(ch):
    global _chide
    ass = "{\\an9\\pos(745,62)\\fnDejaVu Sans Mono\\b1\\fs60\\bord4\\shad0\\1c&H00FF00&\\3c&H000000&}CH %02d" % ch
    mpv_cmd("osd-overlay", 8, "ass-events", ass, 800, 600, 10)   # z=10: always on top of other banners
    if _chide: _chide.cancel()
    _chide = threading.Timer(3.5, lambda: mpv_cmd("osd-overlay", 8, "none", "", 800, 600))
    _chide.daemon = True; _chide.start()

def watch_channel():
    last = None
    while True:
        try:
            with open(f"{BASE}/play_status.socket") as f:
                ch = int(json.load(f)["channel_number"])
        except Exception:
            time.sleep(0.3); continue
        if last is not None and ch != last:
            show_channel(ch)
        last = ch
        time.sleep(0.25)

# Which input devices count as the remote: those whose name starts with this.
# Default is the author's RUPA G60S PRO; set FS42_REMOTE_NAME to use another remote.
REMOTE_NAME = os.environ.get("FS42_REMOTE_NAME", "G60S")

def scan(devs):
    open_paths = set(devs.values())
    for d in glob.glob("/sys/class/input/event*"):
        path = "/dev/input/" + os.path.basename(d)
        try:
            if path not in open_paths and open(d + "/device/name").read().startswith(REMOTE_NAME):
                fdn = os.open(path, os.O_RDONLY | os.O_NONBLOCK); devs[fdn] = path; dev_name[fdn] = open(d + "/device/name").read().strip()
        except OSError:
            pass

threading.Thread(target=watch_channel, daemon=True).start()
dev_name = {}
devs, last_scan, last_press = {}, 0, 0
while True:
    if time.time() - last_scan > 3:   # the remote disconnects when idle
        scan(devs); last_scan = time.time()
    if not devs:
        time.sleep(1); continue
    for fd in select.select(list(devs), [], [], 1)[0]:
        try:
            data = os.read(fd, SIZE * 64)
        except OSError:
            os.close(fd); del devs[fd]; continue
        for i in range(0, len(data) - SIZE + 1, SIZE):
            _, _, etype, code, value = struct.unpack(FMT, data[i:i + SIZE])
            if etype == 1 and code in (KEY_VOLUP, KEY_VOLDOWN):
                if value == 1:
                    hold_start(code)
                elif value == 0:
                    hold_stop(code)
            elif etype == 1 and value == 1 and code in (KEY_UP, KEY_DOWN, KEY_BACK, BTN_RIGHT, KEY_MUTE, KEY_LEFT, KEY_RIGHT) + OK_KEYS:
                if time.time() - last_press > 0.3:
                    last_press = time.time(); handle(code)
            elif etype == 1 and value == 1:
                print("unhandled key", code, file=sys.stderr, flush=True)
