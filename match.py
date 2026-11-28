"""Channel-name keys shared by the guide builder and the Roku app.

The Roku runs the same rules (components/GuideKeys.brs in the Vulcan Roku source). Change both together;
They were checked against each other on 2,087 channel names (2026-11-27): identical.

A key is the normalized name: prefix ("USA - ", "UK: ") removed; HD/FHD/UHD/SD, East/West/Pacific/Feed
dropped; number words as digits; & as AND; a few spelling fixes; letters and digits only.
Tags in front of a key:
  "call:"  local station call letters, "CBS 10 LINCOLN NE (KOLN)" -> "call:KOLN"
  "4k:"    4K channels, so they never match a regular channel
  "w:"     West and Pacific feeds, which air 3 hours later than East
  "pluto:" Pluto TV feeds (a separate schedule from the real channel); only channels named "PLUTO - ..." use them
A leading THE and a trailing USA / US / UK are dropped ("THE WEATHER CHANNEL", "FOX SPORTS 1 USA HD").
Channels also try the name with TV added ("ION HD" -> ION, IONTV).
"""
import re

PREFIX = re.compile(r"^\s*([A-Z0-9+]{2,6})\s*[-:|]\s+")
CALLS = re.compile(r"\(([KW][A-Z]{2,3})(?:[- ]?(?:DT|TV|HD|LD|CD)\d?)?\)")
PAREN = re.compile(r"\([^)]*\)|\[[^\]]*\]")
DROP = {"HD", "FHD", "UHD", "SD", "HEVC", "H265", "EAST", "WEST", "PACIFIC", "FEED", "BACKUP", "ALT"}
NOT_CALLS = DROP | {"WILD", "WAR", "WEB", "KIDS"}
NUMS = {"ONE": "1", "TWO": "2", "THREE": "3", "FOUR": "4", "FIVE": "5", "SIX": "6", "SEVEN": "7",
        "EIGHT": "8", "NINE": "9", "TEN": "10"}
FIX = {"PREMIER": "PREMIERE", "JUNIOR": "JR", "DOCUMENTRY": "DOCUMENTARY"}
# Numbered event feeds ("MLB 04 :", "NBA 7:"), never in any guide. "ESPN 2" and "HBO 2" are real channels.
EVENT = re.compile(r"^[A-Z+]{2,6} (?:0\d{1,2}|\d{1,3} ?:)$")
REGION = {"USA": "us", "US": "us", "UK": "gb", "GB": "gb"}
COUNTRY_TAIL = {"USA", "US", "UK"}
WEST_SHIFT = 3 * 3600
# Old or provider names -> the name the guide uses now (HBO and Cinemax renamed six channels in Sept 2025;
# EPIX became MGM+; Showtime's main channel is Paramount+ with Showtime). Josh's side only: the guide's
# keys don't change. Same table in GuideKeys.brs.
RENAMED = {
    "HBO2": "HBOHITS",
    "HBOSIGNATURE": "HBODRAMA",
    "HBOZONE": "HBOMOVIES",
    "MOREMAX": "CINEMAXHITS",
    "ACTIONMAX": "CINEMAXACTION",
    "5STARMAX": "CINEMAXCLASSICS",
    "SHOWTIME": "PARAMOUNTWITHSHOWTIME",
    "SHOWCASE": "SHOWTIMESHOWCASE",
    "EPIX": "MGM",
    "EPIX2": "MGMHITS",
    "EPIXHITS": "MGMMARQUEE",
    "EPIXDRIVEIN": "MGMDRIVEIN",
    "MGMDRIVE": "MGMDRIVEIN",
    "TURNERCLASSICMOVIES": "TCM",
    "FXM": "FXMOVIES",
    "LMN": "LIFETIMEMOVIESNETWORK",
    "LIFETIMEMOVIES": "LIFETIMEMOVIESNETWORK",
    "PARAMOUNT": "PARAMOUNTNETWORK",
    "HALLMARKMANDM": "HALLMARKMOVIESANDMYSTERIES",
    "FMCFAMILYMOVIECLASSICS": "FAMILYMOVIECLASSICS",
    "SONYMOVIES": "SONYMOVIECHANNEL",
    "SKYCINEMASCIFI": "SKYCINEMASCIFIHORROR",
    "SKYCINEMASELECTOSCARS": "SKYCINEMASELECT",
}


def parse(name):
    s = name.upper().replace("ᴴᴰ", " HD ").replace("&", " AND ")
    region = ""
    pluto = False
    m = PREFIX.match(s)
    if m:
        region = REGION.get(m.group(1), "")
        pluto = m.group(1) == "PLUTO"
        s = s[m.end():]
    if EVENT.match(s.strip()):
        return None
    call = ""
    for c in CALLS.finditer(s):
        if c.group(1) not in NOT_CALLS:
            call = c.group(1)
            break
    raw = re.findall(r"[A-Z0-9]+", s)
    west = "WEST" in raw or "PACIFIC" in raw
    s = PAREN.sub(" ", s)
    words = re.findall(r"[A-Z0-9]+", s)
    is4k = "4K" in words
    words = [NUMS.get(w, FIX.get(w, w)) for w in words if w not in DROP and w != "4K"]
    if len(words) > 1 and words[0] == "THE":
        words = words[1:]
    if len(words) > 1 and words[-1] in COUNTRY_TAIL:
        words = words[:-1]
    bases = []
    if words:
        bases.append("".join(words))
        if len(words) > 1 and words[-1] in ("TV", "CHANNEL"):
            short = "".join(words[:-1])
            if len(re.sub(r"[^A-Z]", "", short)) >= 8:
                bases.append(short)
    return {"region": region, "call": call, "west": west, "is4k": is4k, "bases": bases, "pluto": pluto}


def guide_keys(name, cid=""):
    """Keys a guide channel is published under."""
    p = parse(name)
    if p is None:
        return []
    tag = ("4k:" if p["is4k"] else "") + ("w:" if p["west"] else "")
    if cid.lower().endswith(".pluto"):
        tag = "pluto:" + tag
    return [tag + b for b in p["bases"]]


def channel_plan(name):
    """For one of Josh's channels: (sources to look in, [(key, seconds to add), ...] best first)."""
    p = parse(name)
    if p is None:
        return [], []
    sources = [p["region"]] if p["region"] else ["us", "gb"]
    plan = []
    if p["call"]:
        plan.append(("call:" + p["call"], 0))
    bases = list(p["bases"])
    if bases and not bases[0].endswith("TV"):
        bases.append(bases[0] + "TV")
    bases += [RENAMED[b] for b in p["bases"] if b in RENAMED]
    tags = ["4k:" if p["is4k"] else ""]
    if p["pluto"]:
        tags = ["pluto:" + tags[0], tags[0]]
    for tag in tags:
        if p["west"]:
            plan += [(tag + "w:" + b, 0) for b in bases]
            plan += [(tag + b, WEST_SHIFT) for b in bases]
        else:
            plan += [(tag + b, 0) for b in bases]
    if p["bases"] and not p["is4k"]:
        plan.append(("id:" + p["bases"][-1], WEST_SHIFT if p["west"] else 0))
    return sources, plan


LOCAL_ID = re.compile(r"^(?:ABC|CBS|NBC|FOX|PBS|CW|MNT|MYNETWORKTV|ION|IND|TELEMUNDO|UNIVISION)([KW][A-Z]{2,3})$")


def call_key(cid):
    """'NBCWOWT.us' -> 'call:WOWT' for local stations in the guide, else ''."""
    parts = cid.split(".")
    if len(parts) < 2 or parts[-1].lower() != "us":
        return ""
    m = LOCAL_ID.match(parts[0].upper())
    return "call:" + m.group(1) if m else ""


def id_key(cid):
    """'HBOComedy.us' -> 'id:HBOCOMEDY' (a weaker key from the guide's own channel id).
    West/Pacific ids and Pluto TV feeds are left out so regular channels never borrow them."""
    if cid.lower().endswith(".pluto"):
        return ""
    raw = cid.split(".")[0]
    # "TheMovieChannelExtra" -> "MovieChannelExtra" (names drop a leading THE too)
    raw = re.sub(r"^The(?=[A-Z0-9])", "", raw)
    base = raw.upper()
    if "PACIFIC" in base or base.endswith("WEST"):
        return ""
    base = re.sub(r"[^A-Z0-9]", "", base)
    return "id:" + base if base else ""


def skip_guide_id(cid):
    """Radio feeds (SiriusXM) aren't TV."""
    return cid.lower().endswith(".sxm")
