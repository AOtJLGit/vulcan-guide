"""Builds the small Vulcan guide site from the free iptv-epg.org XMLTV guides.

For each source (US, UK) it writes:
  site/<src>/keys.json       lookup keys (see match.py) -> channel file, for every channel with listings
  site/<src>/ch/<file>.json  that channel's listings from 1 hour ago to 24 hours ahead:
                             [[start, stop, title, description], ...]  (times in Unix seconds)
The Roku turns its own channel names into keys with the same rules, then reads only the files it needs.
No login, lineup or device data is used or stored.
"""
import gzip
import json
import os
import re
import shutil
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

from match import call_key, guide_keys, id_key, skip_guide_id
from datetime import datetime

SOURCES = {
    "us": "https://iptv-epg.org/files/epg-us.xml",
    "gb": "https://iptv-epg.org/files/epg-gb.xml",
}
BEFORE = 3600          # keep the show that started up to an hour ago
AHEAD = 24 * 3600      # and the next 24 hours
DESC_MAX = 240
SAFE = re.compile(r"[^A-Za-z0-9._-]")


def xmltv_time(s):
    # "20261127150000 +0000"
    s = s.strip()
    dt = datetime.strptime(s[:14], "%Y%m%d%H%M%S")
    secs = int((dt - datetime(1970, 1, 1)).total_seconds())
    if len(s) >= 20:
        sign = 1 if s[15] == "+" else -1
        off = int(s[16:18]) * 3600 + int(s[18:20]) * 60
        secs -= sign * off
    return secs


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "vulcan-guide (github actions)"})
    with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    return os.path.getsize(dest)


def build(src, path, out, now):
    lo, hi = now - BEFORE, now + AHEAD
    names = {}
    progs = {}
    for _, el in ET.iterparse(path, events=("end",)):
        tag = el.tag
        if tag == "channel":
            dn = el.findtext("display-name") or ""
            names[el.get("id", "")] = dn.strip()
            el.clear()
        elif tag == "programme":
            try:
                start = xmltv_time(el.get("start", ""))
                stop = xmltv_time(el.get("stop", ""))
            except ValueError:
                el.clear()
                continue
            if stop > lo and start < hi:
                title = (el.findtext("title") or "").strip()
                if title:
                    desc = (el.findtext("desc") or "").strip()
                    if len(desc) > DESC_MAX:
                        desc = desc[: DESC_MAX - 3].rstrip() + "..."
                    progs.setdefault(el.get("channel", ""), []).append([start, stop, title, desc])
            el.clear()
    chdir = os.path.join(out, src, "ch")
    os.makedirs(chdir, exist_ok=True)
    lut = {}
    used = set()

    def add(k, fname, prio):
        cur = lut.get(k)
        if cur is None or prio > cur[1]:
            lut[k] = (fname, prio)

    for cid, items in progs.items():
        if not cid or skip_guide_id(cid):
            continue
        items.sort()
        fname = SAFE.sub("_", cid)
        if fname.lower() in used:
            fname = fname + "_" + str(len(used))
        used.add(fname.lower())
        with open(os.path.join(chdir, fname + ".json"), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, separators=(",", ":"))
        # Real channels (.us, .uk) beat Pluto/Sirius/team feeds; more listings break ties.
        good = 2 if re.search(r"\.(us|uk|gb|ca)$", cid, re.I) else 1
        prio = (good, len(items))
        for k in guide_keys(names.get(cid, ""), cid):
            add(k, fname, prio)
        ck = call_key(cid)
        if ck:
            add(ck, fname, (3, len(items)))
        ik = id_key(cid)
        if ik:
            add(ik, fname, prio)
    table = {k: v[0] for k, v in sorted(lut.items())}
    with open(os.path.join(out, src, "keys.json"), "w", encoding="utf-8") as f:
        json.dump({"source": src, "made": now, "keys": table}, f, ensure_ascii=False, separators=(",", ":"))
    return len(used), sum(len(v) for v in progs.values())


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "site"
    work = sys.argv[2] if len(sys.argv) > 2 else "download"
    os.makedirs(out, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    now = int(time.time())
    status = {"made": now, "sources": {}}
    for src, url in SOURCES.items():
        path = os.path.join(work, "epg-" + src + ".xml")
        if not os.path.exists(path):
            size = fetch(url, path)
        else:
            size = os.path.getsize(path)
        chans, n = build(src, path, out, now)
        status["sources"][src] = {"channels": chans, "listings": n, "downloadBytes": size}
        print(f"{src}: {chans} channels, {n} listings, from {size // 1048576} MB")
        if chans == 0:
            print(f"{src}: no listings found", file=sys.stderr)
            sys.exit(1)
    with open(os.path.join(out, "status.json"), "w") as f:
        json.dump(status, f, indent=1)
    with open(os.path.join(out, "index.html"), "w") as f:
        f.write("<!doctype html><title>Vulcan guide</title><p>Guide data for Vulcan for Roku. "
                "Listings from iptv-epg.org. See status.json.</p>")


if __name__ == "__main__":
    main()
