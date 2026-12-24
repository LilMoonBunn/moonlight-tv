#!__HOME__/FieldStation42/env/bin/python3
"""Moonlight TV  On Demand: a menu to play any show, episode or movie from the library (never the ads).

Runs as an fs42 "executable" channel (cwd = ~/FieldStation42).  The remote writes its buttons
(up/down/left/right/ok/back) to runtime/od.cmd while this channel is on screen.
"""
import datetime, json, os, random, re, signal, socket, subprocess, sys, time
from types import SimpleNamespace

sys.path.insert(0, os.getcwd())
from PIL import Image, ImageDraw, ImageTk  # noqa: E402
import fs42.guide_crt as g  # noqa: E402

RT = g.RT
CMD = os.path.join(RT, "od.cmd")
VOL = os.path.join(RT, "guide.vol")
HIST = os.path.join(RT, "od_history.json")
INFO = os.path.join(RT, "show_info.json")
MYEARS = os.path.join(RT, "movie_years.json")
LIB = os.path.expanduser("~/fs42-lib")
GUIDE_CH, OD_CH = 1, 2
MPV_SOCK = "/tmp/od-mpv.sock"
MIN_LOAD = 2.5          # seconds of black "loading" screen before the picture starts
W, H = 800, 600

# ---------------------------------------------------------------- library
def _natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def vids(folder):
    d = os.path.join(LIB, folder)
    try:
        return [os.path.join(d, f) for f in sorted(os.listdir(d), key=_natkey)
                if f.lower().endswith((".mp4", ".mkv", ".webm")) and os.path.getsize(os.path.join(d, f)) > 0]
    except OSError:
        return []


def ep_info(path):
    """(show name, episode title) for a file."""
    b = SimpleNamespace(content=SimpleNamespace(path=path))
    s, e = g._series_episode(b)
    return s, e


def build_library():
    shows = {}                                   # name -> [paths]
    folders = {}
    for folder, name in g.SHOW_NAMES.items():
        v = vids(folder)
        if v:
            shows[name] = v
            folders[folder] = name
    c404 = {}
    try:
        for f in sorted(os.listdir(LIB)):
            if f.startswith("c404_"):
                for p in vids(f):
                    s, _ = ep_info(p)
                    if s:
                        c404.setdefault(s, []).append(p)
    except OSError:
        pass
    for s in c404:
        c404[s].sort(key=lambda p: _natkey(os.path.basename(p)))
    retro = []
    try:
        conf = json.load(open("confs/shows1_channel.json"))["station_conf"]
        for day in conf.values():
            if isinstance(day, dict):
                for slot in day.values():
                    t = slot.get("tags") if isinstance(slot, dict) else None
                    if t and t in folders and folders[t] not in retro:
                        retro.append(folders[t])
    except Exception:
        pass
    later = [n for n in shows if n not in retro]
    movies = vids("movies")
    return shows, c404, retro, later, movies


def sort_names(names):
    return sorted(names, key=lambda n: re.sub(r"^(the|a)\s+", "", n.lower()))


# ---------------------------------------------------------------- history
def hist_load():
    try:
        return json.load(open(HIST))
    except Exception:
        return []


def hist_add(path):
    h = [p for p in hist_load() if p != path and os.path.exists(p)]
    h.insert(0, path)
    try:
        json.dump(h[:30], open(HIST, "w"))
    except Exception:
        pass


# ---------------------------------------------------------------- drawing
BLUE, BLUE_EDGE = (44, 98, 176), (150, 186, 236)
SEL, SEL_EDGE, SEL_TXT = (250, 238, 140), (255, 255, 232), (20, 24, 40)


def pill(d, x, y, w, h, text, selected, size=26):
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=SEL if selected else BLUE,
                        outline=SEL_EDGE if selected else BLUE_EDGE, width=2)
    f = g.pick(text, size)
    for sz in range(size, 19, -1):
        f = g.pick(text, sz)
        if d.textlength(text, font=f) <= w - 36:
            break
    d.text((x + w / 2, y + h / 2), g.fit(d, text, f, w - 36), font=f, fill=SEL_TXT if selected else (255, 255, 255), anchor="mm")


class Screen:
    def __init__(self, title, items, grid, crumb):
        self.title, self.items, self.grid, self.crumb = title, items, grid, crumb
        self.sel = 0
        self.top = 0                      # first visible row


class App:
    def __init__(self):
        self.shows, self.c404, self.retro, self.later, self.movies = build_library()
        try:
            raw = json.load(open(INFO))
        except Exception:
            raw = {}
        self.info = {g.SHOW_NAMES.get(k, k): v for k, v in raw.items()}
        try:
            self.myears = json.load(open(MYEARS))
        except Exception:
            self.myears = {}
        self.stack = [self.home()]
        self.state = {"proc": None, "vol_t": 0.0, "dirty": True, "pv_key": None, "pv_timer": None}
        self.bg = g.background()

    # ---- menus
    def home(self):
        it = [
            {"label": "All Movies A-Z", "kind": "cat", "data": "movies", "desc": "Your private cinema, open around the clock. Epic adventures and animated masterpieces, always ready when you are."},
            {"label": "Anime", "kind": "cat", "data": "anime", "desc": "Step into worlds of legendary heroes, daring space cowboys and unforgettable adventures. The ultimate anime collection."},
            {"label": "All Shows A-Z", "kind": "cat", "data": "all", "desc": "Every series, every episode, everyone's favorites. The complete collection at your fingertips, whenever the mood strikes."},
            {"label": "Live Action", "kind": "cat", "data": "live", "desc": "Real stars, real drama, real excitement. Coming soon to your premium lineup."},
            {"label": "Recently Watched", "kind": "cat", "data": "recent", "desc": "Pick up right where the magic left off. Your favorite moments, always just a click away."},
            {"label": "Indie Shows", "kind": "cat", "data": "c404", "desc": "Original worlds you won't find anywhere else, handmade by the internet's most daring creators. Discover tomorrow's next big hit today."},
            {"label": "Surprise Me", "kind": "action", "data": "surprise", "desc": "Can't decide? Let us take you on a thrilling journey. Spin the dial and discover something spectacular."},
            {"label": "Random Movie", "kind": "action", "data": "randmovie", "desc": "Lights down, popcorn ready. Let us choose tonight's feature presentation just for you."},
        ]
        s = Screen("On Demand", it, True, "On Demand")
        return s

    def show_screen(self, names, title, crumb):
        it = []
        for n in names:
            eps = self.shows.get(n) or self.c404.get(n) or []
            inf = self.info.get(n, {})
            meta = "  \u00b7  ".join(x for x in (inf.get("year"), f"{len(eps)} episode{'s' if len(eps) != 1 else ''}") if x)
            it.append({"label": n, "kind": "show", "data": n, "meta": meta,
                       "desc": inf.get("desc") or f"{len(eps)} episode{'s' if len(eps) != 1 else ''}"})
        return Screen(title, it, True, crumb)

    def episodes_screen(self, name, crumb):
        eps = self.shows.get(name) or self.c404.get(name) or []
        it = []
        for i, p in enumerate(eps):
            _, e = ep_info(p)
            stem = os.path.splitext(os.path.basename(p))[0]
            m = re.match(r"\s*(\d{1,4})", stem)
            num = int(m.group(1)) if m else i + 1
            it.append({"label": e or g.clean(stem), "num": str(num), "kind": "play", "data": p, "desc": g.desc_for(p)})
        return Screen(name, it, False, crumb)

    def movies_screen(self, paths=None, title="All Movies A-Z", crumb="On Demand > All Movies A-Z"):
        paths = self.movies if paths is None else paths
        if not paths:
            return self.empty_screen(title, crumb)
        it = [{"label": g.clean(os.path.splitext(os.path.basename(p))[0]), "kind": "play", "data": p, "desc": g.desc_for(p),
               "meta": str(self.myears.get(os.path.splitext(os.path.basename(p))[0], ""))} for p in paths]
        return Screen(title, it, False, crumb)

    def empty_screen(self, title, crumb):
        return Screen(title, [{"label": "Nothing here yet", "kind": "none", "data": None,
                               "desc": "New titles will show up here as soon as they are added."}], False, crumb)

    def split_screen(self, kind, crumb):
        name = "Anime" if kind == "anime" else "Live Action"
        sdesc = ("Epic sagas, legendary heroes and unforgettable adventures, one episode after another." if kind == "anime"
                 else "Gripping drama and real-life thrills, one episode after another.")
        mdesc = ("Big-screen anime spectacles, ready for your private premiere." if kind == "anime"
                 else "Blockbuster live action features, ready for your private premiere.")
        it = [{"label": "Series", "kind": "cat", "data": kind + "_series", "desc": sdesc},
              {"label": "Movies", "kind": "cat", "data": kind + "_movies", "desc": mdesc}]
        return Screen(name, it, True, crumb)

    def recent_screen(self):
        it = []
        for p in hist_load():
            if not os.path.exists(p):
                continue
            s, e = ep_info(p)
            lab = f"{s}: {e}" if s and e else g.clean(os.path.splitext(os.path.basename(p))[0])
            it.append({"label": lab, "kind": "play", "data": p, "desc": g.desc_for(p),
                       "meta": str(self.myears.get(os.path.splitext(os.path.basename(p))[0], ""))})
        if not it:
            it = [{"label": "Nothing watched yet", "kind": "none", "data": None, "desc": "Things you play from On Demand will show up here."}]
        return Screen("Recently Watched", it, False, "On Demand > Recently Watched")

    def all_paths(self):
        out = []
        for v in list(self.shows.values()) + list(self.c404.values()):
            out += v
        return out

    # ---- state helpers
    @property
    def cur(self):
        return self.stack[-1]

    def item(self):
        s = self.cur
        return s.items[s.sel] if s.items else None

    def move(self, d_row=0, d_col=0):
        s = self.cur
        n = len(s.items)
        if not n:
            return
        if s.grid:
            new = s.sel + d_row * 2 + d_col
            if d_row and not 0 <= new < n:                 # last row may be short: stop on the last item
                new = n - 1 if new >= n and s.sel // 2 < (n - 1) // 2 else s.sel
        else:
            new = s.sel + d_row + d_col * 6
        new = max(0, min(n - 1, new))
        if new != s.sel:
            s.sel = new
            self.state["dirty"] = True

    def activate(self):
        it = self.item()
        if not it:
            return
        k, dat = it["kind"], it["data"]
        if k == "cat":
            crumb = "On Demand > " + it["label"]
            if dat == "retro":
                self.stack.append(self.show_screen(sort_names(self.retro), it["label"], crumb))
            elif dat == "later":
                self.stack.append(self.show_screen(sort_names(self.later), it["label"], crumb))
            elif dat in ("anime", "live"):
                self.stack.append(self.split_screen(dat, crumb))
            elif dat == "anime_series":
                self.stack.append(self.show_screen(sort_names(list(self.shows)), "Anime Series", crumb))
            elif dat == "anime_movies":
                self.stack.append(self.movies_screen(self.movies, "Anime Movies", crumb))
            elif dat == "live_series":
                self.stack.append(self.empty_screen("Live Action Series", crumb))
            elif dat == "live_movies":
                self.stack.append(self.movies_screen(vids("movies_live"), "Live Action Movies", crumb))
            elif dat == "c404":
                self.stack.append(self.show_screen(sort_names(self.c404), it["label"], crumb))
            elif dat == "all":
                self.stack.append(self.show_screen(sort_names(list(self.shows) + list(self.c404)), it["label"], crumb))
            elif dat == "movies":
                self.stack.append(self.movies_screen())
            elif dat == "recent":
                self.stack.append(self.recent_screen())
        elif k == "show":
            self.stack.append(self.episodes_screen(dat, self.cur.crumb + " > " + it["label"]))
        elif k == "play":
            self.play(dat)
        elif k == "action":
            pool = self.movies if dat == "randmovie" else self.all_paths() + self.movies
            if pool:
                self.play(random.choice(pool))
        self.state["dirty"] = True

    # ---- playback
    def play(self, path):
        hist_add(path)
        try:
            os.unlink(MPV_SOCK)
        except OSError:
            pass
        self.preview_stop_video()
        self.state["loading"] = time.time()
        self.show_loading()
        self.state["proc"] = subprocess.Popen(
            ["mpv", "--fs", "--pause=yes", "--no-terminal", "--really-quiet", "--osd-level=1", "--osd-color=#FF00FF00", "--osd-border-color=#FF000000", "--osd-border-size=3", "--osd-font-size=34", "--osd-bold=yes", "--osd-align-x=left", "--osd-align-y=top", "--osd-margin-x=24", "--osd-margin-y=20", "--no-input-default-bindings",
             f"--input-ipc-server={MPV_SOCK}", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def mpv(self, *cmd):
        try:
            s = socket.socket(socket.AF_UNIX); s.settimeout(1); s.connect(MPV_SOCK)
            s.sendall((json.dumps({"command": list(cmd)}) + "\n").encode()); s.close()
        except Exception:
            pass

    def mpv_get(self, name):
        try:
            s = socket.socket(socket.AF_UNIX); s.settimeout(0.5); s.connect(MPV_SOCK)
            s.sendall((json.dumps({"command": ["get_property", name]}) + "\n").encode())
            data = b""
            while b"\n" not in data:
                chunk = s.recv(4096)
                if not chunk:
                    break
                data += chunk
            s.close()
            for ln in data.split(b"\n"):
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                if "error" in r:
                    return r.get("data") if r["error"] == "success" else None
        except Exception:
            pass
        return None

    def osd(self, text, ms=1800):
        """green on-screen text, like the channel number and volume"""
        self.mpv("show-text", text, ms)

    def show_hint(self, ms=5000):
        """boxed, semi-transparent controls panel (an mpv overlay; it disappears when its connection closes)"""
        lines = [("OK", "Pause / Play"), ("LEFT / RIGHT", "Back / Forward 10 sec"),
                 ("UP / DOWN", "Forward / Back 1 min"), ("BACK", "Return to menu")]
        bw, bh = 500, 196
        img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=14, fill=(0, 0, 0, 165))
        d.text((20, 12), "CONTROLS", font=g.font(26), fill=(0, 255, 0, 255))
        for i, (k, v) in enumerate(lines):
            y = 52 + i * 34
            d.text((20, y), k, font=g.font(24), fill=(255, 255, 255, 255))
            d.text((196, y), v, font=g.font(24), fill=(0, 255, 0, 255))
        raw = bytearray()
        for r, gr, b, a in img.getdata():
            raw += bytes((b * a // 255, gr * a // 255, r * a // 255, a))     # premultiplied BGRA
        path = "/tmp/od-hint.bgra"
        open(path, "wb").write(bytes(raw))
        self.hide_hint()
        try:
            c = socket.socket(socket.AF_UNIX); c.settimeout(1); c.connect(MPV_SOCK)
            c.sendall((json.dumps({"command": ["overlay-add", 3, 24, 20, path, 0, "bgra", bw, bh, bw * 4]}) + "\n").encode())
            self.state["hint_sock"] = c
        except Exception:
            self.state["hint_sock"] = None
        self.root.after(ms, self.hide_hint)

    def show_vol_bar(self, vol, muted, ms=2500):
        """the same bar the other channels show: VOLUME in outlined white text over a black-and-white framed bar, no background"""
        from PIL import ImageFont
        bw, bh = 480, 100                                  # drawn at screen (50, 436); the bar itself at (70, 486)
        img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        try:
            ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 34)
        except Exception:
            ft = g.font(34)
        d.text((20, 42), "MUTE" if muted else "VOLUME", font=ft, fill=(255, 255, 255, 255), anchor="ls",
               stroke_width=3, stroke_fill=(0, 0, 0, 255))
        x0, y0, x1, y1 = 20, 50, 460, 84
        d.rectangle([x0 - 7, y0 - 7, x1 + 7, y1 + 7], outline=(0, 0, 0, 255), width=7)
        d.rectangle([x0 - 3, y0 - 3, x1 + 3, y1 + 3], outline=(255, 255, 255, 255), width=3)
        fill = 0 if muted else max(0.0, min(1.0, vol))
        if fill > 0:
            d.rectangle([x0, y0, x0 + (x1 - x0) * fill, y1], fill=(0, 255, 0, 255))
        raw = bytearray()
        for r, gr, b, a in img.getdata():
            raw += bytes((b * a // 255, gr * a // 255, r * a // 255, a))      # premultiplied BGRA
        path = "/tmp/od-vol.bgra"
        open(path, "wb").write(bytes(raw))
        self.hide_vol_bar()
        try:
            c = socket.socket(socket.AF_UNIX); c.settimeout(1); c.connect(MPV_SOCK)
            c.sendall((json.dumps({"command": ["overlay-add", 4, 50, 436, path, 0, "bgra", bw, bh, bw * 4]}) + "\n").encode())
            self.state["vol_sock"] = c
        except Exception:
            self.state["vol_sock"] = None
        if self.state.get("vol_timer"):
            try:
                self.root.after_cancel(self.state["vol_timer"])
            except Exception:
                pass
        self.state["vol_timer"] = self.root.after(ms, self.hide_vol_bar)

    def hide_vol_bar(self):
        c = self.state.get("vol_sock")
        if c:
            try:
                c.sendall((json.dumps({"command": ["overlay-remove", 4]}) + "\n").encode())
                c.close()
            except Exception:
                pass
        self.state["vol_sock"] = None

    def hide_hint(self):
        c = self.state.get("hint_sock")
        if c:
            try:
                c.sendall((json.dumps({"command": ["overlay-remove", 3]}) + "\n").encode())
                c.close()
            except Exception:
                pass
        self.state["hint_sock"] = None

    def stop_play(self):
        p = self.state["proc"]
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(3)
            except Exception:
                p.kill()
        self.state["proc"] = None

    # ---- drawing
    def render(self):
        s = self.cur
        img = self.bg.copy()
        d = ImageDraw.Draw(img)
        it = self.item()
        title = it["label"] if (it and not s.grid) or (it and s.grid) else s.title
        if it and it["kind"] == "play":
            title = re.sub(r"^\d+\.\s+", "", it["label"])
        lines, tf, sz = [title], g.pick(title, 20), 20
        for sz in range(34, 29, -2):                      # one line, as big as it fits
            tf = g.pick(title, sz)
            if d.textlength(title, font=tf) <= 346:
                lines = [title]
                break
        else:
            for sz in range(27, 19, -1):                  # otherwise two lines
                tf = g.pick(title, sz)
                lines = g.wrap(d, title, tf, 346, 2)
                if not lines[-1].endswith("..."):
                    break
        cy = [114] if len(lines) == 1 else [101, 101 + sz + 3]
        for k, line in enumerate(lines):
            d.text((190, cy[k]), line, font=tf, fill=(8, 14, 26), anchor="lm")
        now = datetime.datetime.now()
        clock = now.strftime("%a ") + g.short_time(now)
        d.text((10, 175), clock, font=g.font(22), fill=(20, 52, 104), anchor="lm")
        meta = (it or {}).get("meta")
        if meta and it:
            line1 = f"{s.title} - {it['label']}"
            f1 = g.pick(line1, 21)
            for sz in range(21, 15, -1):
                f1 = g.pick(line1, sz)
                if d.textlength(line1, font=f1) <= 350:
                    break
            d.text((190, 163), g.fit(d, line1, f1, 350), font=f1, fill=(34, 56, 92), anchor="lm")
            d.text((190, 186), meta, font=g.font(21), fill=(20, 52, 104), anchor="lm")
        else:
            bar = s.crumb.replace("On Demand > ", "").replace(" > ", " - ")
            d.text((190, 175), g.fit(d, bar, g.font(27), 350), font=g.font(27), fill=(34, 56, 92), anchor="lm")
        desc = (it or {}).get("desc") or ""
        if desc:
            df = g.font(24, False)
            for k, line in enumerate(g.wrap(d, desc, df, 770, 2)):
                d.text((14, 203 + k * 27), line, font=df, fill=(255, 255, 255))
        x, y, w, h = g.PV
        d.rectangle([x - 3, y - 3, x + w + 2, y + h + 2], fill=(255, 255, 255))
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=(0, 0, 0))     # the live preview sits on top of this
        # body
        n = len(s.items)
        if s.grid:
            rows = (n + 1) // 2
            vis, rh, y0 = 4, 68, 284
            sel_row = s.sel // 2
            s.top = max(0, min(s.top, sel_row)) if sel_row < s.top else max(s.top, sel_row - vis + 1)
            for r in range(s.top, min(rows, s.top + vis)):
                for c in range(2):
                    i = r * 2 + c
                    if i < n:
                        pill(d, 30 + c * 380, y0 + (r - s.top) * rh, 360, 52, s.items[i]["label"], i == s.sel)
            if s.top + vis < rows:
                d.text((W // 2, 556), "More  \u25bc  Choices", font=g.font(20), fill=(255, 255, 255), anchor="mm")
            if s.top > 0:
                d.text((W // 2, 270), "More  \u25b2  Choices", font=g.font(20), fill=(255, 255, 255), anchor="mm")
        else:
            vis, rh, y0 = 6, 46, 278
            s.top = s.sel if s.sel < s.top else max(s.top, s.sel - vis + 1)
            s.top = max(0, min(s.top, max(0, n - vis)))
            for r in range(s.top, min(n, s.top + vis)):
                row = s.items[r]
                if row.get("num"):                            # episode numbers sit in their own aligned column
                    yy = y0 + (r - s.top) * rh
                    pill(d, 30, yy, 740, 40, "", r == s.sel, 25)
                    col = SEL_TXT if r == s.sel else (255, 255, 255)
                    d.text((112, yy + 20), row["num"], font=g.font(25), fill=col, anchor="rm")
                    d.line([(128, yy + 8), (128, yy + 32)], fill=(120, 110, 60) if r == s.sel else BLUE_EDGE, width=2)
                    tf2 = g.pick(row["label"], 25)
                    for sz2 in range(25, 19, -1):
                        tf2 = g.pick(row["label"], sz2)
                        if d.textlength(row["label"], font=tf2) <= 610:
                            break
                    d.text((146, yy + 20), g.fit(d, row["label"], tf2, 610), font=tf2, fill=col, anchor="lm")
                else:
                    pill(d, 30, y0 + (r - s.top) * rh, 740, 40, row["label"], r == s.sel, 25)
            if n > vis:
                d.text((W - 24, 559), f"{s.sel + 1} / {n}", font=g.font(14), fill=(190, 214, 240), anchor="rm")
            if s.top > 0:
                d.text((W // 2, 268), "More  \u25b2  Choices", font=g.font(20), fill=(255, 255, 255), anchor="mm")
            if s.top + vis < n:
                d.text((W // 2, 559), "More  \u25bc  Choices", font=g.font(20), fill=(255, 255, 255), anchor="mm")
        d.rectangle([0, 572, W, H], fill=(5, 20, 56))
        d.text((14, 586), "UP/DOWN Move" + ("   LEFT/RIGHT Page" if not s.grid else ""), font=g.font(16), fill=(190, 214, 240), anchor="lm")
        back = "BACK TV Guide" if len(self.stack) == 1 else "BACK Back"
        d.text((W - 14, 586), "OK Select   " + back, font=g.font(16), fill=(255, 210, 80), anchor="rm")
        return img

    # ---- preview
    def preview_target(self):
        it = self.item()
        if not it:
            return None
        if it["kind"] == "play":
            return (it["data"], 60)
        if it["kind"] == "show":
            eps = self.shows.get(it["data"]) or self.c404.get(it["data"]) or []
            return (eps[0], 90) if eps else None
        return None

    def preview_stop_video(self):
        self.prev.current = "stopped"
        self.prev._send("stop")

    def schedule_preview(self):
        if self.state["pv_timer"]:
            self.root.after_cancel(self.state["pv_timer"])
        self.state["pv_timer"] = self.root.after(450, lambda: self.prev.show(self.preview_target()))

    # ---- main
    def run(self):
        import tkinter as tk
        root = tk.Tk()
        self.root = root
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.title("Moonlight TV On Demand")
        root.overrideredirect(True)
        root.geometry(f"{sw}x{sh}+0+0")
        root.config(cursor="none", bg="black")
        label = tk.Label(root, bd=0, highlightthickness=0, bg="black")
        label.place(x=0, y=0, width=sw, height=sh)
        k = sw / W
        pvx, pvy, pvw, pvh = g.PV
        frame = tk.Frame(root, bd=0, highlightthickness=0, bg="black")
        frame.place(x=int(pvx * k), y=int(pvy * k), width=int(pvw * k), height=int(pvh * k))
        self.prev = g.Preview()
        photo = {}

        def place_frame():
            frame.place(x=int(pvx * k), y=int(pvy * k), width=int(pvw * k), height=int(pvh * k))

        def show_loading():
            frame.place_forget()
            img = Image.new("RGB", (W, H), (0, 0, 0))
            ImageDraw.Draw(img).text((W // 2, H // 2), "LOADING...", font=g.font(34), fill=(0, 255, 0), anchor="mm")
            if (sw, sh) != (W, H):
                img = img.resize((sw, sh), Image.BILINEAR)
            photo["p"] = ImageTk.PhotoImage(img)
            label.configure(image=photo["p"])
            root.update_idletasks()

        self.show_loading = show_loading

        def draw():
            img = self.render()
            if (sw, sh) != (W, H):
                img = img.resize((sw, sh), Image.BILINEAR)
            photo["p"] = ImageTk.PhotoImage(img)
            label.configure(image=photo["p"])

        def leave():
            self.stop_play()
            try:
                open(os.path.join(RT, "guide.last"), "w").write(str(OD_CH))
                open(os.path.join(RT, "channel.socket"), "w").write(json.dumps({"command": "direct", "channel": GUIDE_CH}))
            except Exception:
                pass

        def handle(word):
            if word == "up":
                self.move(d_row=-1)
            elif word == "down":
                self.move(d_row=1)
            elif word == "left":
                self.move(d_col=-1)
            elif word == "right":
                self.move(d_col=1)
            elif word == "ok":
                self.activate()
            elif word == "back":
                if len(self.stack) > 1:
                    self.stack.pop()
                    self.state["dirty"] = True
                else:
                    leave()
                    return
            self.schedule_preview()

        def play_handle(word):
            if word == "back":
                self.stop_play()
            elif self.state.get("loading"):
                return
            elif word == "ok":
                self.mpv("cycle", "pause")
                time.sleep(0.05)
                self.osd("PAUSED" if self.mpv_get("pause") else "PLAY", 1500)
            elif word in ("left", "right"):
                self.mpv("seek", -10 if word == "left" else 10)
                self.osd("\u25c4\u25c4  BACK 10 SEC" if word == "left" else "FORWARD 10 SEC  \u25ba\u25ba", 1500)
            elif word in ("up", "down"):
                self.mpv("seek", 60 if word == "up" else -60)
                self.osd("FORWARD 1 MIN  \u25ba\u25ba" if word == "up" else "\u25c4\u25c4  BACK 1 MIN", 1500)

        def vol_poll():
            try:
                v = json.load(open(VOL))
            except Exception:
                return
            if v["t"] != self.state["vol_t"] and time.time() - v["t"] < 2.5:
                self.state["vol_t"] = v["t"]
                self.show_vol_bar(v["vol"], bool(v.get("muted")))

        def poll():
            playing = self.state["proc"] is not None
            words = []
            try:
                if os.path.exists(CMD) and os.path.getsize(CMD) > 0:
                    with open(CMD, "r+") as f:
                        words = f.read().split(); f.seek(0); f.truncate()
            except Exception:
                pass
            if playing:
                ld = self.state.get("loading")
                if ld and time.time() - ld > MIN_LOAD and self.mpv_get("time-pos") is not None:
                    self.state["loading"] = None
                    self.mpv("set_property", "pause", False)
                    root.withdraw()
                    self.show_hint()
                for w in words:
                    play_handle(w)
                vol_poll()
                if self.state["proc"] is not None and self.state["proc"].poll() is not None:
                    self.state["proc"] = None
                if self.state["proc"] is None:                  # came back to the menu
                    self.state["loading"] = None
                    place_frame()
                    root.deiconify(); root.geometry(f"{sw}x{sh}+0+0"); root.update_idletasks()
                    self.state["dirty"] = True
                    self.prev.current = None
                    self.schedule_preview()
            else:
                for w in words:
                    handle(w)
            if self.state["dirty"] and self.state["proc"] is None:
                self.state["dirty"] = False
                draw()
            root.after(80, poll)

        def clock_tick():
            if self.state["proc"] is None:
                self.state["dirty"] = True
            root.after(20000, clock_tick)

        def cleanup(*_):
            self.stop_play()
            try:
                self.prev.stop()
            except Exception:
                pass
            try:
                os.unlink(os.path.join(RT, "od.pid"))
            except OSError:
                pass
            os._exit(0)

        signal.signal(signal.SIGTERM, cleanup)
        signal.signal(signal.SIGINT, cleanup)
        try:
            open(CMD, "w").close()
            open(os.path.join(RT, "od.pid"), "w").write(str(os.getpid()))
        except Exception:
            pass
        draw()
        root.update()
        self.prev.start(frame.winfo_id())
        self.prev.show(None)
        root.after(80, poll)
        root.after(20000, clock_tick)
        try:
            root.mainloop()
        finally:
            cleanup()


if __name__ == "__main__":
    if "--png" in sys.argv:                       # render a still: ondemand.py --png out.png [screens deep: cat idx ...]
        a = App()
        class _R: pass
        steps = [int(x) for x in sys.argv[sys.argv.index("--png") + 2:]]
        for i, idx in enumerate(steps):
            a.cur.sel = idx
            a.activate()
        a.render().save(sys.argv[sys.argv.index("--png") + 1])
    else:
        App().run()
