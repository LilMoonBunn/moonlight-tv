"""Moonlight TV guide: satellite-style grid with a live video preview box.

Draws the whole 800x600 screen with PIL, shows it in a Tk window, and embeds a small
muted mpv player in the preview box.  The remote script (fs42-remote.py) sends
"up" / "down" / "left" / "right" lines through runtime/guide.cmd and reads the selected
channel number from runtime/guide.sel when OK is pressed.
"""
import datetime
import json
import os
import re
import socket
import subprocess
import sys
import time
import unicodedata

sys.path.append(os.getcwd())

from PIL import Image, ImageDraw, ImageFont

W, H = 800, 600
RT = os.path.join(os.getcwd(), "runtime")
CMD_FILE = os.path.join(RT, "guide.cmd")
SEL_FILE = os.path.join(RT, "guide.sel")
LAST_FILE = os.path.join(RT, "guide.last")
VOL_FILE = os.path.join(RT, "guide.vol")   # written by the remote on every volume key
DEFAULT_IMG = os.path.join(RT, "guide_default_43.png")
LOGO_IMG = os.path.join(RT, "guide_logo.png")
DESC_FILE = os.path.join(RT, "guide_desc.json")
PREVIEW_SOCK = "/tmp/fs42-guide-preview.sock"

FB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FTITLE = "/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf"      # old-style "TV Guide" lettering

PV = (548, 14, 236, 177)          # preview box x, y, w, h
GRID_X = 160                       # where program cells start
GRID_W = W - GRID_X
ROW_H = 55
HEAD_Y = 258
HEAD_H = 34
ROWS_Y = HEAD_Y + HEAD_H + 2
VISIBLE = 5
HIDDEN_CHANNELS = ()
NO_DESC_CHANNELS = ("Ads", "Music")

# the channel list creeps up the screen all the time, like the original guide did
DRIFT_PX_PER_SEC = 14.0            # scroll speed (0 = stand still)
DRIFT_PAUSE = 3.0                  # seconds it waits after a button press before creeping again

_fonts = {}
_desc = None


def font(size, bold=True):
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FB if bold else FR, size)
    return _fonts[key]


JP_FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def pick(text, size, bold=True):
    """font() for the text, or a Japanese-capable font when it has kanji/kana."""
    if any(ord(ch) >= 0x2E80 for ch in str(text)):
        key = ("jp", size)
        if key not in _fonts:
            _fonts[key] = ImageFont.truetype(JP_FONT, size, index=0)
        return _fonts[key]
    return font(size, bold)


def title_font(size):
    key = ("title", size)
    if key not in _fonts:
        try:
            _fonts[key] = ImageFont.truetype(FTITLE, size)
        except Exception:
            _fonts[key] = ImageFont.truetype(FB, size)
    return _fonts[key]


def clean(title):
    t = unicodedata.normalize("NFKC", str(title or ""))
    t = re.sub(r"\[[^\]]*\]", "", t)
    t = re.sub(r"^\s*\d{1,4}\s*[-.:]?\s+", "", t)
    t = "".join(c for c in t if ord(c) < 0x250 or 0x1E00 <= ord(c) <= 0x1EFF or 0x2010 <= ord(c) <= 0x203A or 0x3000 <= ord(c) <= 0x30FF or 0x3400 <= ord(c) <= 0x9FFF)
    t = re.sub(r"\s+", " ", t).strip(" -:|")
    return t or "Programming"


def fit(draw, text, fnt, maxw):
    if draw.textlength(text, font=fnt) <= maxw:
        return text
    while text and draw.textlength(text + "...", font=fnt) > maxw:
        text = text[:-1]
    return text.rstrip() + "..."


def wrap(draw, text, fnt, maxw, max_lines):
    words = text.split()
    lines, cur = [], ""
    for i, w in enumerate(words):
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= maxw:
            cur = trial
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines:
                break
    else:
        if cur:
            lines.append(cur)
        return lines
    rest = " ".join([lines[-1]] + words[i:])
    lines[-1] = fit(draw, rest, fnt, maxw)
    return lines[:max_lines]


def short_time(dt):
    return dt.strftime("%I:%M %p").lstrip("0")


def gradient(w, h, top, bottom):
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * k) for i in range(3)))
    return img


_bg = None


def background():
    global _bg
    if _bg is not None:
        return _bg.copy()
    img = gradient(W, 200, (238, 245, 251), (176, 204, 228))
    sw = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    ImageDraw.Draw(sw).ellipse([-200, -160, 520, 120], fill=(255, 255, 255, 70))
    img.paste(sw, (0, 0), sw)
    full = Image.new("RGB", (W, H))
    full.paste(img, (0, 0))
    full.paste(gradient(W, 58, (92, 170, 222), (40, 120, 196)), (0, 200))
    full.paste(gradient(W, H - 258, (16, 62, 134), (8, 36, 92)), (0, 258))
    d = ImageDraw.Draw(full)
    d.rectangle([0, 148, W, 198], fill=(178, 208, 232))
    d.line([(0, 198), (W, 198)], fill=(236, 246, 252), width=2)
    d.line([(176, 152), (176, 194)], fill=(240, 248, 253), width=3)
    # Moonlight TV logo
    try:
        logo = Image.open(LOGO_IMG).convert("RGBA")
        logo = logo.resize((142, 142), Image.LANCZOS)
        full.paste(logo, (16, 4), logo)
    except Exception:
        d.rounded_rectangle([14, 12, 140, 138], 22, fill=(24, 30, 80))
        d.text((77, 75), "Moonlight TV", font=font(18), fill=(255, 220, 60), anchor="mm")
    d.text((190, 32), "Moonlight TV", font=title_font(54), fill=(96, 112, 138))
    _bg = full
    return full.copy()


def load_desc():
    global _desc
    if _desc is None:
        try:
            _desc = json.load(open(DESC_FILE))
        except Exception:
            _desc = {}
    return _desc


def desc_for(path):
    if not path:
        return ""
    d = load_desc()
    m = re.search(r"\[([^\]]+)\]\.mp4$", path)
    if m and ("yt:" + m.group(1)) in d:
        return d["yt:" + m.group(1)]
    stem = os.path.splitext(os.path.basename(path))[0]
    return d.get(stem, "")


# network names have no spaces; these are how the guide spells them (channel column / info bar)
COL_NAMES = {"AmericaTheBeautiful": "Nat Cam", "Japan": "日本"}
INFO_NAMES = {"Music": "Music Videos", "OnDemand": "On Demand", "AmericaTheBeautiful": "America the Beautiful"}
# folder name under ~/fs42-lib -> how the guide and On Demand spell the show. Add one line per show folder.
SHOW_NAMES = {"myshow_a": "My Show A", "myshow_b": "My Show B", "myshow_c": "My Show C"}

# Optional: series that share one folder are told apart by the start of the file name: (regex, display name)
C404_SERIES = []
C404_FOLDERS = {}   # optional: "c404_<series>" folder -> display name (On Demand "Indie Shows")


def _block_path(b):
    src = getattr(b, "src", b)
    c = getattr(src, "content", None)
    if c is None or isinstance(c, list):
        return ""
    return getattr(c, "path", "") or ""


def _series_episode(b):
    """(series name, episode name) for a cell, or (None, None) for movies, cams and one-offs."""
    p = _block_path(b)
    m = re.search(r"/fs42-lib/([^/]+)/", p)
    if not m:
        return None, None
    folder = m.group(1)
    stem = os.path.splitext(os.path.basename(p))[0]
    if folder in SHOW_NAMES:
        return SHOW_NAMES[folder], clean(stem)
    if not folder.startswith("c404_"):
        return None, None
    t = unicodedata.normalize("NFKC", stem)
    t = re.sub(r"\[[^\]]*\]", "", t)
    t = re.sub(r"^\s*\d{1,3}\s*-\s*", "", t).strip()
    t = t.replace("\uff5c", "|")
    name = None
    for pat, nm in C404_SERIES:
        if re.search(pat, t, re.I):
            name = nm
            break
    name = name or C404_FOLDERS.get(folder)
    if not name:
        return None, None
    ep = t
    pats = [pat.lstrip("^") for pat, _ in C404_SERIES]
    mm = re.match(r"^(?:" + "|".join(pats) + r")!?\s*[:-]*\s*(.*)$", t, re.I) if pats else None
    ep = mm.group(1) if mm else t
    ep = re.sub(r"^(?:-\s*)+", "", ep.strip())
    ep = re.sub(r"^Ep\.?\s*(\d+)\s*[:-]\s*", r"Ep \1 - ", ep, flags=re.I)
    ep = re.sub(r"^Ep\.?\s*(\d+)\s*-\s*(.*)$", r"Ep \1 - \2", ep, flags=re.I)
    if ep.isupper():
        ep = ep.title()
    return name, clean(ep) if ep else None


def show_name(b):
    return _series_episode(b)[0]


def episode_name(b):
    return _series_episode(b)[1]


def station_rows():
    from fs42.station_manager import StationManager

    out = []
    for s in StationManager().stations:
        if s.get("hidden") or s["network_name"] in HIDDEN_CHANNELS:
            continue
        out.append(s)
    return out


def block_at(station, when):
    try:
        if station.get("network_type") in ("guide", "web") or not station.get("_has_schedule"):
            return None
        from fs42.liquid_manager import LiquidManager

        return LiquidManager().get_programming_block(station["network_name"], when)
    except Exception:
        return None


def preview_target(station, now):
    """(path, seek seconds) for what is on this channel right now, or None."""
    b = block_at(station, now)
    if b is None or type(b).__name__ == "LiquidOffAirBlock":
        return None
    c = getattr(b, "content", None)
    try:
        if isinstance(c, list):                      # loop channels (the ads) have no single show
            c = [x for x in c if getattr(x, "path", None)]
            if not c:
                return None
            pick = c[int(now.timestamp() // 40) % len(c)]
            return pick.path, 0
        if c is None or not getattr(c, "path", None):
            return None
        seek = max(0, int((now - b.start_time).total_seconds()))
        dur = float(getattr(c, "duration", 0) or 0)
        if dur and seek > dur - 15:
            seek = max(0, int(dur - 15))
        return c.path, seek
    except Exception:
        return None


class GuideModel:
    def __init__(self):
        self.stations = station_rows()
        self.sel = 0
        self.cursor = datetime.datetime.now()
        self.win_start = None
        self.rows = []
        self.timings = []
        self.refresh()

    @staticmethod
    def window_for(t):
        if t.minute >= 30:
            return t.replace(minute=30, second=1, microsecond=0)
        return t.replace(minute=0, second=1, microsecond=0)

    def refresh(self):
        from fs42.guide_builder import PreviewBlock, ScheduleQuery

        now = datetime.datetime.now()
        floor = self.window_for(now)
        if self.cursor < now:
            self.cursor = now
        if self.win_start is None or self.win_start < floor:
            self.win_start = floor
        while self.cursor >= self.win_start + datetime.timedelta(seconds=5400 - 60):
            self.win_start += datetime.timedelta(minutes=30)
        while self.cursor < self.win_start and self.win_start > floor:
            self.win_start -= datetime.timedelta(minutes=30)
        rows = []
        for s in self.stations:
            if s.get("network_type") == "guide" or not s.get("_has_schedule"):
                entries = [PreviewBlock(s.get("network_long_name", s["network_name"]), width=5400)]
            else:
                try:
                    entries = ScheduleQuery.query_slot(s["network_name"], self.win_start, True)
                except Exception:
                    entries = [PreviewBlock("No programming data", width=5400)]
            rows.append(entries)
        self.rows = rows
        self.timings = [short_time(self.win_start + datetime.timedelta(minutes=30 * k)) for k in range(3)]
        self.sel = min(self.sel, max(0, len(rows) - 1))

    def move(self, step):
        n = len(self.rows)
        if n:
            self.sel = (self.sel + step) % n

    def cell_index(self, r, when=None):
        when = when or self.cursor
        off = (when - self.win_start).total_seconds()
        acc = 0
        last = None
        for i, c in enumerate(self.rows[r]):
            if c.width <= 0:
                continue
            last = i
            if off < acc + c.width:
                return i
            acc += c.width
        return last

    def sel_block(self):
        return block_at(self.stations[self.sel], self.cursor)

    def step_time(self, direction):
        now = datetime.datetime.now()
        b = self.sel_block()
        if b is None:
            self.cursor += datetime.timedelta(minutes=30 * direction)
        elif direction > 0:
            self.cursor = b.end_time + datetime.timedelta(seconds=2)
        else:
            self.cursor = b.start_time - datetime.timedelta(seconds=2)
        if self.cursor < now:
            self.cursor = now
        if self.cursor > now + datetime.timedelta(days=14):
            self.cursor = now + datetime.timedelta(days=14)
        self.refresh()

    def select_channel(self, number):
        for i, s in enumerate(self.stations):
            if int(s["channel_number"]) == int(number):
                self.sel = i
                return

    def sel_channel_number(self):
        return int(self.stations[self.sel]["channel_number"]) if self.stations else 0


def draw_rows(model, now, base=None):
    """Channel rows on their own strip, one extra row above and below, so they can slide."""
    rows, stations, n, sel = model.rows, model.stations, len(model.rows), model.sel
    base = sel if base is None else base
    slide = n > VISIBLE
    count = VISIBLE + 2 if slide else n
    strip = Image.new("RGBA", (W, count * ROW_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(strip)
    if slide:
        order = [(base + k - VISIBLE // 2 - 1) % n for k in range(count)]
    else:
        order = list(range(n))
    for vi, r in enumerate(order):
        ry = vi * ROW_H
        is_sel = r == sel
        d.rectangle([0, ry, GRID_X - 3, ry + ROW_H - 3], fill=(28, 70, 140) if is_sel else (10, 34, 86))
        s = stations[r]
        cn = int(s["channel_number"]); two = cn >= 10; three = cn >= 100
        d.text((8 if three else 10, ry + ROW_H // 2 - 1), str(cn), font=font(21 if three else 26 if two else 28), fill=(255, 255, 255), anchor="lm")
        nx = 60 if three else 52 if two else 48
        nsize = 20
        while nsize > 15 and d.textlength(COL_NAMES.get(s["network_name"], str(s["network_name"])), font=pick(COL_NAMES.get(s["network_name"], str(s["network_name"])), nsize)) > GRID_X - nx - 8:
            nsize -= 1
        d.text((nx, ry + ROW_H // 2 - 1), fit(d, COL_NAMES.get(s["network_name"], str(s["network_name"])), pick(COL_NAMES.get(s["network_name"], str(s["network_name"])), nsize), GRID_X - nx - 8), font=pick(COL_NAMES.get(s["network_name"], str(s["network_name"])), nsize),
               fill=(255, 210, 80) if is_sel else (196, 218, 244), anchor="lm")
        hot_i = model.cell_index(r) if is_sel else None
        cx = float(GRID_X)
        for i, c in enumerate(rows[r]):
            if c.width <= 0:
                continue
            cw = min(GRID_W * c.width / 5400, W - cx)
            if cw <= 0:
                break
            if cw < 6:
                cx += cw
                continue
            hot = is_sel and i == hot_i
            fill = (246, 168, 28) if hot else ((30, 82, 158) if is_sel else (18, 56, 128))
            d.rectangle([cx, ry, cx + cw - 3, ry + ROW_H - 3], fill=fill)
            txt = (show_name(c) or clean(c.title)) if cw > 52 else ""
            if txt:
                prefix = "< " if getattr(c, "started_earlier", False) else ""
                suffix = " >" if getattr(c, "ends_later", False) and cw > 80 else ""
                fnt = pick(txt, 19)
                lines = wrap(d, prefix + txt + suffix, fnt, cw - 16, 2)
                col = (16, 20, 30) if hot else (255, 255, 255)
                if len(lines) == 1:
                    d.text((cx + 8, ry + ROW_H // 2 - 1), lines[0], font=fnt, fill=col, anchor="lm")
                else:
                    d.text((cx + 8, ry + ROW_H // 2 - 11), lines[0], font=fnt, fill=col, anchor="lm")
                    d.text((cx + 8, ry + ROW_H // 2 + 11), lines[1], font=fnt, fill=col, anchor="lm")
            cx += cw
    return strip, slide


def render_parts(model, now, preview_img=None, base=None):
    """Everything except the sliding rows (base picture) plus the row strip."""
    img = background()
    d = ImageDraw.Draw(img)
    rows = model.rows
    stations = model.stations
    sel = model.sel
    st = stations[sel]
    ci = model.cell_index(sel)
    cell = rows[sel][ci] if ci is not None else None
    blk = model.sel_block()

    title = (episode_name(cell) or clean(cell.title)) if cell else "Programming"
    tfont = pick(title, 22)
    for k, line in enumerate(wrap(d, title, tfont, 346, 2)):
        d.text((190, 90 + k * 25), line, font=tfont, fill=(8, 14, 26))

    clock = now.strftime("%a ") + short_time(now)
    cfont = font(24)
    for csize in (24, 22, 20):
        cfont = font(csize)
        if d.textlength(clock, font=cfont) <= 156:
            break
    d.text((10, 175), clock, font=cfont, fill=(20, 52, 104), anchor="lm")
    if st.get("network_type") == "loop":
        slot = "All day"
    elif blk is not None:
        slot = f"{short_time(blk.start_time)} - {short_time(blk.end_time)}"
    else:
        slot = short_time(model.win_start)
    ROWY = 175
    d.text((190, ROWY), slot, font=font(21), fill=(20, 52, 104), anchor="lm")
    ch_txt = f"{INFO_NAMES.get(st['network_name'], st['network_name'])}  Ch {int(st['channel_number'])}"
    chx = 190 + d.textlength(slot, font=font(21)) + 18
    if d.textlength(ch_txt, font=font(19)) > 540 - chx:
        ch_txt = f"Ch {int(st['channel_number'])}"
    d.text((chx, ROWY), fit(d, ch_txt, font(19), 540 - chx), font=font(19), fill=(34, 56, 92), anchor="lm")

    desc = ""
    if st["network_name"] not in NO_DESC_CHANNELS and blk is not None:
        c = getattr(blk, "content", None)
        if c is not None and not isinstance(c, list):
            desc = desc_for(getattr(c, "path", ""))
    if desc:
        for k, line in enumerate(wrap(d, desc, font(19, False), 764, 2)):
            d.text((18, 203 + k * 25), line, font=font(19, False), fill=(255, 255, 255))

    x, y, w, h = PV
    d.rectangle([x - 3, y - 3, x + w + 2, y + h + 2], fill=(255, 255, 255))
    if preview_img is not None:
        img.paste(preview_img.resize((w, h)), (x, y))
    else:
        img.paste(Image.new("RGB", (w, h), (0, 0, 0)), (x, y))

    d.rectangle([0, HEAD_Y, W, HEAD_Y + HEAD_H], fill=(6, 26, 70))
    d.text((12, HEAD_Y + HEAD_H // 2), model.cursor.strftime("%a %m/%d").replace(" 0", " "),
           font=font(19), fill=(255, 255, 255), anchor="lm")
    for k, label in enumerate(model.timings):
        cx = GRID_X + GRID_W * k / 3
        d.text((cx + 8, HEAD_Y + HEAD_H // 2), label, font=font(20), fill=(255, 255, 255), anchor="lm")
        d.line([(cx, HEAD_Y + 4), (cx, HEAD_Y + HEAD_H - 4)], fill=(70, 120, 190), width=2)
    off = (now - model.win_start).total_seconds()
    if 0 <= off <= 5400:
        mx = GRID_X + GRID_W * off / 5400
        d.polygon([(mx - 6, HEAD_Y + HEAD_H), (mx + 6, HEAD_Y + HEAD_H), (mx, HEAD_Y + HEAD_H - 8)],
                  fill=(255, 255, 255))

    fy = ROWS_Y + VISIBLE * ROW_H + 1
    d.rectangle([0, fy, W, H], fill=(5, 20, 56))
    my = (fy + H) // 2
    d.text((14, my), "UP/DOWN Channel   LEFT/RIGHT Time", font=font(14), fill=(190, 214, 240), anchor="lm")
    d.text((W - 14, my), "OK Watch   BACK Exit", font=font(14), fill=(255, 210, 80), anchor="rm")

    strip, slide = draw_rows(model, now, base)
    return img, strip, slide


def compose(parts, offset=0.0):
    """Put the row strip on the base picture; offset is in rows (+1 = rows sit one row lower)."""
    base, strip, slide = parts
    img = base.copy()
    if slide:
        top = int(round(ROW_H - offset * ROW_H))
        top = max(0, min(top, strip.height - VISIBLE * ROW_H))
        crop = strip.crop((0, top, W, top + VISIBLE * ROW_H))
    else:
        crop = strip
    img.paste(crop, (0, ROWS_Y), crop)
    return img


def render(model, now, preview_img=None):
    return compose(render_parts(model, now, preview_img))


class Preview:
    def __init__(self):
        self.proc = None
        self.current = None

    def start(self, wid):
        subprocess.run(["pkill", "-f", "fs42-guide-preview"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            os.unlink(PREVIEW_SOCK)
        except OSError:
            pass
        self.proc = subprocess.Popen(
            ["mpv", "--idle=yes", "--force-window=yes", "--mute=yes", "--no-osc",
             "--no-input-default-bindings", "--osd-level=0", "--really-quiet", "--no-terminal",
             "--keepaspect=yes", "--loop-file=inf", "--image-display-duration=inf",
             "--title=fs42-guide-preview", f"--wid={wid}",
             f"--input-ipc-server={PREVIEW_SOCK}", "--hwdec=no"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(40):
            if os.path.exists(PREVIEW_SOCK):
                break
            time.sleep(0.1)

    def _send(self, *cmd):
        try:
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(1)
            s.connect(PREVIEW_SOCK)
            s.sendall((json.dumps({"command": list(cmd)}) + "\n").encode())
            s.close()
        except Exception:
            pass

    def show(self, target):
        key = target if target else "default"
        if key == self.current:
            return
        self.current = key
        if target:
            path, seek = target
            self._send("set_property", "start", str(seek))
            self._send("loadfile", path, "replace")
        else:
            self._send("set_property", "start", "0")
            self._send("loadfile", DEFAULT_IMG, "replace")

    def stop(self):
        try:
            if self.proc:
                self.proc.terminate()
        except Exception:
            pass
        subprocess.run(["pkill", "-f", "fs42-guide-preview"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def default_preview_image():
    try:
        return Image.open(DEFAULT_IMG).convert("RGB")
    except Exception:
        return None


def run(user_conf, queue=None):
    import tkinter as tk
    from PIL import ImageTk

    root = tk.Tk()
    root.title("Moonlight TV Guide")
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.overrideredirect(True)
    root.geometry(f"{sw}x{sh}+0+0")
    root.config(cursor="none", bg="black")
    label = tk.Label(root, bd=0, highlightthickness=0, bg="black")
    label.place(x=0, y=0, width=sw, height=sh)

    pv_frame = tk.Frame(root, bd=0, highlightthickness=0, bg="black")
    pvx, pvy, pvw, pvh = PV
    k = sw / W
    pv_frame.place(x=int(pvx * k), y=int(pvy * k), width=int(pvw * k), height=int(pvh * k))

    # volume pop-up (the mpv volume bar is hidden behind this window)
    VX, VY, VW, VH = 60, 470, 480, 92
    vol_cv = tk.Canvas(root, width=int(VW * k), height=int(VH * k), bd=0, highlightthickness=0, bg="#0a2256")
    vol_state = {"t": 0.0, "shown": False}

    def vol_draw(v, muted):
        c = vol_cv; c.delete("all")
        c.create_rectangle(1, 1, VW * k - 2, VH * k - 2, outline="#ffffff", width=3)
        label = "MUTE" if muted else "VOLUME"
        c.create_text(20 * k, 24 * k, text=label, anchor="w", fill="#ffffff", font=("DejaVu Sans Mono", int(20 * k), "bold"))
        bx0, by0, bx1, by1 = 20 * k, 46 * k, (VW - 20) * k, 76 * k
        c.create_rectangle(bx0 - 3, by0 - 3, bx1 + 3, by1 + 3, fill="#000000", outline="#ffffff", width=2)
        fill = 0 if muted else max(0.0, min(1.0, v))
        if fill > 0:
            c.create_rectangle(bx0, by0, bx0 + (bx1 - bx0) * fill, by1, fill="#00ff00", outline="")

    def vol_poll():
        try:
            d = json.load(open(VOL_FILE))
            if time.time() - d["t"] < 2.5:
                if d["t"] != vol_state["t"]:
                    vol_state["t"] = d["t"]; vol_draw(d["vol"], d["muted"])
                if not vol_state["shown"]:
                    vol_cv.place(x=int(VX * k), y=int(VY * k)); vol_state["shown"] = True
                root.tk.call("raise", str(vol_cv))   # (Canvas.lift would raise canvas items, not the widget)
                return
        except FileNotFoundError:
            pass
        except Exception as e:
            import traceback; print("guide vol error", traceback.format_exc())
        if vol_state["shown"]:
            vol_cv.place_forget(); vol_state["shown"] = False

    model = GuideModel()
    try:
        model.select_channel(int(open(LAST_FILE).read().strip()))
    except Exception:
        pass
    prev = Preview()
    default_img = default_preview_image()
    state = {"photo": None, "minute": -1, "pv_timer": None, "last_refresh": time.time(),
             "parts": None, "pos": float(model.sel), "target": None, "t": time.time(),
             "last_input": 0.0, "drawn": None, "base": model.sel}

    def write_sel():
        try:
            with open(SEL_FILE, "w") as f:
                f.write(str(model.sel_channel_number()))
        except Exception:
            pass

    def show_frame(force=False):
        offset = round(state["pos"]) - state["pos"]            # rows; 0 = row sits exactly on the highlight
        key = (int(round(offset * ROW_H)), id(state["parts"]))
        if not force and key == state["drawn"]:
            return
        state["drawn"] = key
        img = compose(state["parts"], offset)
        if (sw, sh) != (W, H):
            img = img.resize((sw, sh), Image.BILINEAR)
        state["photo"] = ImageTk.PhotoImage(img)
        label.configure(image=state["photo"])

    def rebuild():
        now = datetime.datetime.now()
        n = max(1, len(model.rows))
        state["base"] = int(round(state["pos"])) % n
        state["parts"] = render_parts(model, now, default_img, state["base"])
        state["minute"] = now.minute
        show_frame(True)

    def update_preview():
        state["pv_timer"] = None
        prev.show(preview_target(model.stations[model.sel], datetime.datetime.now()))

    def schedule_preview(delay=700):
        if state["pv_timer"]:
            root.after_cancel(state["pv_timer"])
        state["pv_timer"] = root.after(delay, update_preview)

    def sync_scroll():
        """Keep the row strip centred on the scroll position; the highlight stays on the selected channel."""
        n = len(model.rows)
        if not n:
            return
        if state["pos"] >= n:
            state["pos"] -= n
            if state["target"] is not None:
                state["target"] -= n
        elif state["pos"] < 0:
            state["pos"] += n
            if state["target"] is not None:
                state["target"] += n
        if int(round(state["pos"])) % n != state["base"]:
            rebuild()

    def tick():
        now = time.time()
        dt = min(0.25, now - state["t"])
        state["t"] = now
        n = len(model.rows)
        if state["target"] is not None:
            diff = state["target"] - state["pos"]
            state["pos"] += diff * 0.35
            if abs(diff) < 0.02:
                state["pos"] = state["target"]
                state["target"] = None
        elif n > VISIBLE and DRIFT_PX_PER_SEC and now - state["last_input"] > DRIFT_PAUSE:
            state["pos"] += DRIFT_PX_PER_SEC / ROW_H * dt          # the list never stops creeping
        sync_scroll()
        show_frame()
        root.after(45, tick)

    def move_rows(step):
        """Move the selection; the list glides so the newly selected row ends up in the middle."""
        n = len(model.rows)
        if not n:
            return
        model.sel = (model.sel + step) % n
        cur = int(round(state["pos"]))
        d = (model.sel - cur) % n
        if d > n // 2:
            d -= n
        state["target"] = cur + d
        state["last_input"] = time.time()
        rebuild()
        write_sel()
        schedule_preview()

    def poll():
        vol_poll()
        try:
            if os.path.exists(CMD_FILE) and os.path.getsize(CMD_FILE) > 0:
                with open(CMD_FILE, "r+") as f:
                    lines = f.read().split()
                    f.seek(0)
                    f.truncate()
                for ln in lines:
                    if ln == "up":
                        move_rows(-1)
                    elif ln == "down":
                        move_rows(1)
                    elif ln in ("left", "right"):
                        state["last_input"] = time.time()
                        state["pos"] = float(round(state["pos"])); state["target"] = None
                        model.step_time(1 if ln == "right" else -1)
                        rebuild(); write_sel()
        except Exception as e:
            print("guide poll error", e)
        if queue is not None and queue.qsize() > 0:
            try:
                msg = queue.get(timeout=0.2)
            except Exception:
                msg = None
            if msg == "hide_window":
                prev.stop()
                root.destroy()
                return
        now = datetime.datetime.now()
        if now.minute != state["minute"]:
            if time.time() - state["last_refresh"] > 25:
                try:
                    model.refresh(); state["last_refresh"] = time.time()
                except Exception as e:
                    print("guide refresh error", e)
            rebuild()
        root.after(100, poll)

    try:
        open(CMD_FILE, "w").close()
    except Exception:
        pass
    rebuild()
    write_sel()
    root.update()
    prev.start(pv_frame.winfo_id())
    prev.show(None)
    schedule_preview(400)
    root.after(100, poll)
    root.after(45, tick)
    try:
        root.mainloop()
    finally:
        prev.stop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--png":
        m = GuideModel()
        if len(sys.argv) > 3:
            m.sel = int(sys.argv[3])
        parts = render_parts(m, datetime.datetime.now(), default_preview_image())
        off = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
        compose(parts, off).save(sys.argv[2])
        print("saved", sys.argv[2])
    else:
        run({}, None)
