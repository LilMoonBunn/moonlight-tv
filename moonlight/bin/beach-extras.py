#!/usr/bin/env python3
"""Beach cam extras: a WeatherStar-style info bar and the weather-channel music on the live beach channels."""
import datetime, random, zoneinfo, glob, json, math, os, socket, subprocess, threading, time, urllib.request

BASE = os.path.expanduser("~/FieldStation42/runtime")
MUSIC = os.path.expanduser("~/Music/beach")
VOLUME = 100
# national park cam channel: YouTube id -> banner label, NWS station (for the weather line), lat/lon (for sun times)
PARKCAMS = {
    "_2DJ94GGUcg": {"tz": "America/Denver", "label": "YELLOWSTONE NATIONAL PARK, WY", "station": "KWYS", "lat": 44.66, "lon": -111.10, "fallback": "Old Faithful and the geyser basins"},
    "DCEmLAn1mmk": {"tz": "America/Los_Angeles", "label": "YOSEMITE NATIONAL PARK, CA", "station": None, "lat": 37.75, "lon": -119.59, "fallback": "Yosemite Conservancy live cams"},
    "vk62QErdX4Q": {"tz": "America/Los_Angeles", "label": "YOSEMITE FALLS, CA", "station": None, "lat": 37.75, "lon": -119.60, "fallback": "Lower Yosemite Fall"},
    "XhBUrjhJm1A": {"tz": "America/Denver", "label": "GRAND TETON NATIONAL PARK, WY", "station": "KJAC", "lat": 43.65, "lon": -110.71, "fallback": "The Teton Range"},
    "AylWnPkXd-U": {"tz": "America/New_York", "label": "ACADIA NATIONAL PARK, ME", "station": "KBHB", "lat": 44.32, "lon": -68.25, "fallback": "Jordan Pond and the Bubbles"},
    "uLgdUiT9WZQ": {"tz": "America/Anchorage", "label": "KATMAI NATIONAL PARK, AK", "station": "PAKN", "lat": 58.56, "lon": -155.79, "fallback": "Brooks Camp from Dumpling Mountain"},
    "mfm9cjg6Khw": {"tz": "America/Anchorage", "label": "KATMAI NATIONAL PARK, AK", "station": "PAKN", "lat": 58.56, "lon": -155.79, "fallback": "Naknek River, Brooks Camp"},
}
JAPANCAMS = {
 "L-OvwDX8fpY": {"label_en": "Ogimi, Okinawa", 
  "label": "沖縄 大宜味村",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 26.69,
  "lon": 128.13,
  "fallback": "沖縄の海辺"
 },
 "5ZIw5x5jnQg": {"label_en": "Bise Beach, Okinawa", 
  "label": "沖縄 本部町 備瀬",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 26.7,
  "lon": 127.88,
  "fallback": "備瀬の海岸"
 },
 "oOGLOLR8VKw": {"label_en": "Nagasaki Harbor", 
  "label": "長崎港",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 32.75,
  "lon": 129.87,
  "fallback": "長崎の夜景と港"
 },
 "yETDDgrE2E4": {"label_en": "Hakata Station, Fukuoka", 
  "label": "福岡 博多駅前",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 33.59,
  "lon": 130.42,
  "fallback": "博多駅前の様子"
 },
 "iy8A4LMT_TU": {"label_en": "Nakasu, Fukuoka", 
  "label": "福岡 中洲",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 33.59,
  "lon": 130.41,
  "fallback": "博多・中洲の街角"
 },
 "PeElJClXtzE": {"label_en": "Sakurajima, Kagoshima", 
  "label": "鹿児島 桜島",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 31.58,
  "lon": 130.66,
  "fallback": "活火山・桜島"
 },
 "SWVZ3TVEMuk": {"label_en": "Sakurajima, Kagoshima", 
  "label": "鹿児島 桜島",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 31.59,
  "lon": 130.56,
  "fallback": "鹿児島湾と桜島"
 },
 "ihLs7YihtSM": {"label_en": "Miyajima, Hiroshima", 
  "label": "広島 宮島",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 34.3,
  "lon": 132.32,
  "fallback": "厳島神社のある宮島"
 },
 "6OgYfTMOmhY": {"label_en": "Dotonbori, Osaka", 
  "label": "大阪 道頓堀",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 34.669,
  "lon": 135.5,
  "fallback": "グリコ看板のある道頓堀"
 },
 "SBZ2KTUSsSA": {"label_en": "Dotonbori, Osaka", 
  "label": "大阪 道頓堀",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 34.668,
  "lon": 135.5,
  "fallback": "道頓堀の街並み"
 },
 "-nSBtuB98FM": {"label_en": "Kiyomizu-dera, Kyoto", 
  "label": "京都 清水寺",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 34.995,
  "lon": 135.785,
  "fallback": "東山と京都の町並み"
 },
 "2WB7nCKjijg": {"label_en": "Arashiyama, Kyoto", 
  "label": "京都 嵐山 渡月橋",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 35.01,
  "lon": 135.68,
  "fallback": "嵯峨嵐山・渡月橋"
 },
 "TJsy_Z7wgPs": {"label_en": "Hisaya-odori Park, Nagoya", 
  "label": "名古屋 久屋大通公園",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 35.17,
  "lon": 136.91,
  "fallback": "名古屋のオアシス21周辺"
 },
 "1cnReFAU04k": {"label_en": "Mt. Fuji, Lake Kawaguchi", 
  "label": "富士山 河口湖",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 35.5,
  "lon": 138.76,
  "fallback": "河口湖と富士山"
 },
 "ZWiRpUCPH8k": {"label_en": "Mt. Fuji, Chureito Pagoda", 
  "label": "富士山 新倉山浅間公園",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 35.5,
  "lon": 138.8,
  "fallback": "忠霊塔と富士山"
 },
 "F5WdUg_4KYY": {"label_en": "Minato Mirai, Yokohama", 
  "label": "横浜 みなとみらい",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 35.45,
  "lon": 139.64,
  "fallback": "横浜港とベイブリッジ"
 },
 "dfVK7ld38Ys": {"label_en": "Shibuya Crossing, Tokyo", 
  "label": "東京 渋谷スクランブル交差点",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 35.659,
  "lon": 139.7,
  "fallback": "世界一有名な交差点"
 },
 "_k-5U7IeK8g": {"label_en": "Tokyo Bay", 
  "label": "東京 東京湾",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 35.63,
  "lon": 139.77,
  "fallback": "東京湾とレインボーブリッジ"
 },
 "T8K4Lp_AY9s": {"label_en": "Susukino, Sapporo", 
  "label": "札幌 すすきの交差点",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 43.055,
  "lon": 141.35,
  "fallback": "北海道・札幌の繁華街"
 },
 "TPIzbMwlrOI": {"label_en": "Tanukikoji, Sapporo", 
  "label": "札幌 狸小路",
  "tz": "Asia/Tokyo",
  "wx": True,
  "ja": True, "fs_top": 48, "fs_top_en": 42, "fs_bot": 42,
  "font": "Noto Sans CJK JP",
  "lat": 43.06,
  "lon": 141.35,
  "fallback": "札幌の雪道"
 }
}
# channel -> label, weather station
CHANNELS = {
    10: {"cams": PARKCAMS},
    11: {"cams": JAPANCAMS, "music": os.path.expanduser("~/Music/citypop")},
}
OVERLAY_ID = 7
FLIP_SECONDS = 8          # how long each bottom line stays up before flipping
_wx = {}
_music = None
_music_dir = None
_sock = None


def mpv(*cmd):
    global _sock
    for _ in range(2):
        try:
            if _sock is None:
                _sock = socket.socket(socket.AF_UNIX); _sock.settimeout(1)
                _sock.connect(f"{BASE}/mpv.socket")
            _sock.setblocking(False)
            try:
                while _sock.recv(65536):
                    pass
            except BlockingIOError:
                pass
            _sock.settimeout(1)
            _sock.sendall((json.dumps({"command": list(cmd)}) + "\n").encode())
            return True
        except Exception:
            try:
                _sock.close()
            except Exception:
                pass
            _sock = None
    return False


def prop(name):
    # one-shot query on its own connection; None if mpv has no value yet
    try:
        c = socket.socket(socket.AF_UNIX); c.settimeout(1); c.connect(f"{BASE}/mpv.socket")
        c.sendall((json.dumps({"command": ["get_property", name], "request_id": 77}) + "\n").encode())
        buf = b""
        while True:
            buf += c.recv(65536)
            for line in buf.split(b"\n"):
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("request_id") == 77:
                    c.close()
                    return r.get("data") if r.get("error") == "success" else None
    except Exception:
        return None


def cam_for(ch):
    """Config of whatever is on screen for this channel (the park channel rotates), or None."""
    c = CHANNELS[ch]
    if "cams" not in c:
        return c
    path = str(prop("path") or "")
    for vid, cam in c["cams"].items():
        if vid in path:
            return dict(cam, key=vid)
    return None


def stream_ready(ch):
    # true only once the cam stream itself is on screen (not the previous channel or the static)
    path = str(prop("path") or "")
    ok = ("nph-zms" in path) if "cams" not in CHANNELS[ch] else any(v in path for v in CHANNELS[ch]["cams"])
    return ok and prop("video-params") is not None


def compass(deg):
    names = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    return names[int((deg % 360) / 22.5 + 0.5) % 16]


def fetch_weather(station):
    try:
        req = urllib.request.Request(f"https://api.weather.gov/stations/{station}/observations/latest",
                                     headers={"User-Agent": "moonlight-tv-box", "Accept": "application/geo+json"})
        p = json.load(urllib.request.urlopen(req, timeout=10))["properties"]
        parts = []
        t = p.get("temperature", {}).get("value")
        if t is not None:
            parts.append("%d\u00b0F" % round(t * 9 / 5 + 32))
        if p.get("textDescription"):
            parts.append(p["textDescription"])
        w = p.get("windSpeed", {}).get("value")
        d = p.get("windDirection", {}).get("value")
        if w is not None:
            mph = round(w * 0.621371)
            parts.append("Wind %s %d mph" % (compass(d) if d is not None else "", mph) if mph else "Wind calm")
        return "   ".join(parts)
    except Exception:
        return None


WMO_JA = {0: "快晴", 1: "晴れ", 2: "薄曇り", 3: "曇り", 45: "霧", 48: "霧", 51: "霧雨", 53: "霧雨", 55: "霧雨",
          56: "霧雨", 57: "霧雨", 61: "雨", 63: "雨", 65: "強い雨", 66: "雨", 67: "雨", 71: "雪", 73: "雪", 75: "大雪",
          77: "雪", 80: "にわか雨", 81: "にわか雨", 82: "激しい雨", 85: "にわか雪", 86: "にわか雪",
          95: "雷雨", 96: "雷雨", 99: "雷雨"}


def fetch_om(key):
    """Current conditions in Japanese from Open-Meteo (no key); key is 'om:lat,lon'."""
    try:
        lat, lon = key[3:].split(",")
        url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,weather_code,"
               "wind_speed_10m&wind_speed_unit=ms" % (lat, lon))
        c = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "moonlight-tv-box"}), timeout=10))["current"]
        return "気温 %d°C   %s   風 %d m/s" % (round(c["temperature_2m"]), WMO_JA.get(int(c["weather_code"]), ""), round(c["wind_speed_10m"]))
    except Exception:
        return None


def wx_key(c):
    if c.get("wx"):
        return "om:%s,%s" % (c["lat"], c["lon"])
    return c.get("station")


def weather_loop():
    while True:
        stations = {}
        for ch, c in CHANNELS.items():
            for cc in (c["cams"].values() if "cams" in c else [c]):
                if wx_key(cc):
                    stations[wx_key(cc)] = 1
        for st in stations:
            txt = fetch_om(st) if st.startswith("om:") else fetch_weather(st)
            if txt:
                _wx[st] = txt
        time.sleep(600)


# banner colours by local hour: (top colour, bottom colour) - deep blue night, pink/orange sunrise,
# bright sky blue by day, orange/purple sunset
SKY = [
    (0.0,  (10, 14, 40),   (24, 30, 84)),
    (5.0,  (24, 28, 76),   (70, 50, 110)),
    (6.5,  (255, 150, 110), (120, 90, 160)),
    (7.6,  (255, 190, 110), (80, 140, 210)),
    (9.5,  (80, 160, 235),  (30, 105, 195)),
    (12.0, (60, 165, 245),  (20, 115, 205)),
    (16.3, (80, 155, 230),  (40, 110, 195)),
    (17.6, (255, 150, 70),  (170, 70, 120)),
    (18.6, (96, 54, 136),   (34, 32, 96)),
    (20.0, (20, 24, 70),    (10, 14, 40)),
    (24.0, (10, 14, 40),    (24, 30, 84)),
]


def sky_colors(hour):
    for (h0, t0, b0), (h1, t1, b1) in zip(SKY, SKY[1:]):
        if h0 <= hour <= h1:
            k = (hour - h0) / (h1 - h0)
            lerp = lambda x, y: tuple(x[i] + (y[i] - x[i]) * k for i in range(3))
            return lerp(t0, t1), lerp(b0, b1)
    return SKY[0][1], SKY[0][2]


def ass_col(c):
    return "&H%02X%02X%02X&" % (int(c[2]), int(c[1]), int(c[0]))


def local_hour(tz=None):
    """Hour of day (0-24) where the cam is; the box's own clock when no tz is given."""
    now = datetime.datetime.now(zoneinfo.ZoneInfo(tz)) if tz else datetime.datetime.now()
    return now.hour + now.minute / 60


def banner(y, height=74, strips=14, hour=None):
    if hour is None:
        hour = local_hour()
    top, bot = sky_colors(hour)
    out = []
    for i in range(strips):
        k = i / (strips - 1)
        col = tuple(top[j] + (bot[j] - top[j]) * k for j in range(3))
        y0 = y + round(i * height / strips)
        y1 = y + round((i + 1) * height / strips)
        out.append("{\\an7\\pos(0,%d)\\p1\\1c%s\\bord0\\shad0}m 0 0 l 800 0 800 %d 0 %d{\\p0}"
                   % (y0, ass_col(col), y1 - y0 + 1, y1 - y0 + 1))
    return out


def sun_times(lat, lon, day=None, tz=None, h24=False):
    """Sunrise and sunset (local time) from the standard NOAA formulas."""
    day = day or datetime.date.today()
    n = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    la = math.radians(lat)
    ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(decl)) - math.tan(la) * math.tan(decl)))
    if tz:
        utc_off = datetime.datetime.now(zoneinfo.ZoneInfo(tz)).utcoffset().total_seconds() / 3600.0
    else:
        utc_off = -time.timezone / 3600.0 + (1 if time.localtime().tm_isdst > 0 else 0)
    def clock(minutes_utc):
        local = (minutes_utc / 60.0 + utc_off) % 24
        h, m = int(local), int(round((local % 1) * 60))
        if m == 60:
            h, m = (h + 1) % 24, 0
        if h24:
            return "%d:%02d" % (h, m)
        return "%d:%02d %s" % (h % 12 or 12, m, "AM" if h < 12 else "PM")
    rise = 720 - 4 * (lon + ha) - eqt
    sset = 720 - 4 * (lon - ha) - eqt
    return clock(rise), clock(sset)


def bottom_line(c):
    if int(time.time() // FLIP_SECONDS) % 2 == 1:
        rise, sset = sun_times(c["lat"], c["lon"], tz=c.get("tz"), h24=bool(c.get("ja")))
        if c.get("ja"):
            return "日の出 %s    日の入 %s" % (rise, sset)
        return "Sunrise %s    Sunset %s" % (rise, sset)
    return _wx.get(wx_key(c), c.get("fallback", "Live from the Gulf Coast"))


def top_is_english(c):
    return bool(c.get("label_en")) and int(time.time() // 10) % 3 == 2


def draw(c):
    en = top_is_english(c)
    line2 = bottom_line(c)
    hr = local_hour(c.get("tz"))
    ev = banner(0, hour=hr)
    ev.append("{\\an7\\pos(0,71)\\p1\\1c&HFFFFFF&\\bord0\\shad0}m 0 0 l 800 0 800 3 0 3{\\p0}")
    ev.append("{\\an5\\pos(400,38)\\fnDejaVu Sans\\b1\\fs38\\bord3\\shad0\\1c&H50D2FF&\\3c&H000000&}%s" % (c["label_en"] if en else c["label"]))
    ev += banner(526, hour=hr)
    ev.append("{\\an7\\pos(0,526)\\p1\\1c&HFFFFFF&\\bord0\\shad0}m 0 0 l 800 0 800 3 0 3{\\p0}")
    ev.append("{\\an5\\pos(400,564)\\fnDejaVu Sans\\b1\\fs32\\bord3\\shad0\\1c&HFFFFFF&\\3c&H000000&}%s" % line2)
    fnt = c.get("font", "DejaVu Sans")
    ev = [e.replace("\\fs38", "\\fs%d" % (c.get("fs_top_en", c.get("fs_top", 38)) if en else c.get("fs_top", 38))).replace("\\fs32", "\\fs%d" % c.get("fs_bot", 32)) for e in ev]
    ev = [e.replace("DejaVu Sans", fnt) for e in ev]
    mpv("osd-overlay", OVERLAY_ID, "ass-events", "\n".join(ev), 800, 600)


COVER_ID = 9
# SMPTE-style colour bars as a raw 800x600 BGRA bitmap (osd-overlay's ASS drawing drifts because mpv maps it onto the cropped video area)
BARS_FILE = os.path.expanduser("~/.cache/tune-bars-800x600.bgra")
def _make_bars():
    K = (0x13, 0x13, 0x13)
    top = [(192, 192, 192), (192, 192, 0), (0, 192, 192), (0, 192, 0), (192, 0, 192), (192, 0, 0), (0, 0, 192)]
    mid = [(0, 0, 192), K, (192, 0, 192), K, (0, 192, 192), K, (192, 192, 192)]
    xs = [0, 114, 229, 343, 457, 571, 686, 800]
    bot = [(0, 143, (0x00, 0x21, 0x4C)), (143, 286, (255, 255, 255)), (286, 429, (0x32, 0x00, 0x6A)), (429, 571, K),
           (571, 609, (10, 10, 10)), (609, 647, K), (647, 686, (29, 29, 29)), (686, 800, K)]
    def row(segs):
        return b"".join(bytes((c[2], c[1], c[0], 255)) * (b - a) for a, b, c in segs)
    r_top = row([(xs[i], xs[i + 1], top[i]) for i in range(7)])
    r_mid = row([(xs[i], xs[i + 1], mid[i]) for i in range(7)])
    r_bot = row(bot)
    return r_top * 400 + r_mid * 50 + r_bot * 150
def draw_cover():
    if not os.path.exists(BARS_FILE):
        os.makedirs(os.path.dirname(BARS_FILE), exist_ok=True)
        open(BARS_FILE, "wb").write(_make_bars())
    mpv("overlay-add", 5, 0, 0, BARS_FILE, 0, "bgra", 800, 600, 3200)
def clear_cover():
    mpv("overlay-remove", 5)


COVER_MAX = 9.0      # never keep the screen black longer than this (so "technical difficulties" screens still show)
_cover = {"on": False, "since": 0.0, "old": None, "gave_up": None}


def cover_set(on):
    if on and not _cover["on"]:
        draw_cover()
    elif not on and _cover["on"]:
        clear_cover()
    _cover["on"] = on
    if not on:
        _cover["since"] = 0.0


def handle_cover(ch, ready):
    """Black out the frozen old frame while a stream loads (or after the remote left a cam channel)."""
    now = time.time()
    forced = False
    try:
        if os.path.exists(f"{BASE}/beach.cover"):
            d = json.load(open(f"{BASE}/beach.cover")); os.remove(f"{BASE}/beach.cover")
            _cover["old"] = d.get("path")
            _cover["on"] = False; forced = True   # draw it from our own connection
            _cover["since"] = d.get("t", now)
    except Exception:
        pass
    want = _cover["on"] or forced
    if ch in CHANNELS:
        if ready:
            want = False
        elif not _cover["on"] and prop("path") != _cover["gave_up"]:
            want = True; _cover["since"] = now
    elif _cover["on"] or forced:
        path = prop("path")
        if path and path != _cover["old"] and prop("video-params") is not None:
            want = False
    if (_cover["on"] or forced) and _cover["since"] and now - _cover["since"] > COVER_MAX:
        want = False; _cover["gave_up"] = prop("path")
    if want:
        if not _cover["on"]:
            _cover["since"] = now
            draw_cover()
        _cover["on"] = True
    else:
        cover_set(False)


def clear():
    mpv("osd-overlay", OVERLAY_ID, "none", "", 800, 600)


def music_on(folder=None):
    global _music, _music_dir
    folder = folder or MUSIC
    if _music and _music.poll() is None:
        if folder == _music_dir:
            return
        _music.terminate()   # moved to a channel with its own music
        _music = None
    _music_dir = folder
    files = glob.glob(folder + "/*.mp3")
    random.shuffle(files)   # a different song first every time you tune in
    if not files:
        return
    _music = subprocess.Popen(["mpv", "--no-config", "--no-video", "--no-terminal", "--really-quiet",
                               "--shuffle", "--loop-playlist=inf", f"--volume={VOLUME}", "--audio-display=no",
                               "--title=beach-music"] + files,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_muted = False


def set_cam_mute(on):
    # the park cams carry their own sound; on that channel the beach music replaces it
    global _muted
    if on != _muted:
        mpv("set_property", "mute", on)
        _muted = on


def music_off():
    global _music
    if _music and _music.poll() is None:
        _music.terminate()
    _music = None


def main():
    threading.Thread(target=weather_loop, daemon=True).start()
    active = None
    last_draw = 0
    last_phase = -1
    while True:
        try:
            with open(f"{BASE}/play_status.socket") as f:
                ch = int(json.load(f)["channel_number"])
        except Exception:
            time.sleep(0.5); continue
        handle_cover(ch, (ch in CHANNELS) and stream_ready(ch))
        try:
            sup = int(open(f"{BASE}/beach.suppress").read().strip())
        except Exception:
            sup = None
        if sup is not None and (sup != ch or time.time() - os.path.getmtime(f"{BASE}/beach.suppress") > 10):
            try: os.remove(f"{BASE}/beach.suppress")
            except OSError: pass
            sup = None
        if ch in CHANNELS and sup == ch:
            if active is not None:
                clear(); active = None
            time.sleep(0.2); continue
        if ch in CHANNELS and not stream_ready(ch):
            if active is not None:
                clear(); active = None
            time.sleep(0.05); continue
        if ch in CHANNELS:
            cam = cam_for(ch)
            if cam is None:
                time.sleep(0.2); continue
            music_on(CHANNELS[ch].get("music"))
            if "cams" in CHANNELS[ch]:
                set_cam_mute(True)
            key = (ch, cam.get("key"))
            phase = (int(time.time() // FLIP_SECONDS) % 2, top_is_english(cam))
            if active != key or phase != last_phase or time.time() - last_draw > 15:
                draw(cam); active = key; last_draw = time.time(); last_phase = phase
        else:
            if active is not None:
                clear(); active = None
            music_off()
            set_cam_mute(False)
        time.sleep(0.25)


if __name__ == "__main__":
    main()
