#!/usr/bin/env python3
"""Keeps ~/.cache/yt-cams warm: every 45 min, re-resolves every YouTube cam URL used by the streaming channels, using the
exact yt-dlp arguments mpv uses, so yt-dlp-cached can answer instantly. Run as cam-url-refresh.service."""
import glob, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from importlib.machinery import SourceFileLoader
yc = SourceFileLoader("ytc", os.path.expanduser("~/.local/bin/yt-dlp-cached")).load_module()
ARGS = ["--no-warnings", "-J", "--flat-playlist", "--sub-format", "ass/srt/best", "--sub-langs", "all", "--write-srt", "--no-playlist", "--"]
CONFS = os.path.expanduser("~/FieldStation42/confs/*_channel.json")


def urls():
    u = []
    for f in glob.glob(CONFS):
        try:
            for s in json.load(open(f))["station_conf"].get("streams", []):
                if "youtube.com/watch" in s["url"] and s["url"] not in u:
                    u.append(s["url"])
        except Exception:
            pass
    return u


def one(url):
    try:
        r = yc.run_real(ARGS + [url])
        if r.returncode == 0 and len(r.stdout) > 100:
            yc.save(yc.path_for(url), r.stdout); return True
    except Exception:
        pass
    return False


def main():
    while True:
        us = urls(); t = time.time()
        with ThreadPoolExecutor(4) as ex:
            ok = sum(ex.map(one, us))
        print("%s refreshed %d/%d in %.0fs" % (time.strftime("%F %T"), ok, len(us), time.time() - t), flush=True)
        time.sleep(45 * 60)


if __name__ == "__main__":
    main()
