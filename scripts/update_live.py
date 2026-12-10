#!/usr/bin/env python3
"""Refresh the JTWC part of the `const LIVE={...}` block in index.html.

Fetches the newest JTWC warning for the storm, parses it, and rewrites only:
  asof, jtwc.{warning,issued,next,obs,now,fc} and ui.dist.
The IMD block and the written summary (ui headline, steps, alert) are left alone.
If anything fails, index.html is left untouched and the script exits 0 with a warning.
Test locally:  JTWC_FILE=sample.txt python3 scripts/update_live.py
"""
import json, math, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

STORM = os.environ.get("JTWC_STORM", "io0626")
URLS = [f"https://www.metoc.navy.mil/jtwc/products/{STORM}web.txt",
        f"https://www.metoc.navy.mil/jtwc/products/{STORM}.tcw",
        f"https://www.nrlmry.navy.mil/atcf_web/docs/current_storms/{STORM}web.txt"]
HTML = os.environ.get("HTML_FILE", "index.html")
MVT = timezone(timedelta(hours=5))
KADH = (1.87, 73.52)
MALE = (4.175, 73.51)


def log(m): print(m, flush=True)
def warn(m): print(f"::warning::{m}", flush=True)


def fetch():
    if os.environ.get("JTWC_FILE"):
        return open(os.environ["JTWC_FILE"], encoding="utf-8", errors="replace").read()
    for u in URLS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(u + f"?cb={int(datetime.now().timestamp())}",
                    headers={"User-Agent": "Mozilla/5.0 (compatible; kaani-tracker/1.0)", "Cache-Control": "no-cache"})
                t = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
                if "WARNING" in t.upper() and "KT" in t.upper():
                    log(f"fetched {u} ({len(t)} bytes)"); return t
                log(f"{u}: unexpected content")
            except Exception as e:
                log(f"{u} attempt {attempt+1}: {e}")
    return None


def ts(ddhhmm, ref):
    """DDHHMM(Z) -> aware UTC datetime nearest to ref."""
    d, h, m = int(ddhhmm[:2]), int(ddhhmm[2:4]), int(ddhhmm[4:6])
    best = None
    for dm in (-1, 0, 1):
        y, mo = ref.year, ref.month + dm
        if mo < 1: y, mo = y - 1, 12
        if mo > 12: y, mo = y + 1, 1
        try: c = datetime(y, mo, d, h, m, tzinfo=timezone.utc)
        except ValueError: continue
        if best is None or abs(c - ref) < abs(best - ref): best = c
    if best is None: raise ValueError(f"bad date/time {ddhhmm}")
    return best


def iso(dt): return dt.astimezone(MVT).strftime("%Y-%m-%dT%H:%M:%S+05:00")


def parse(txt):
    t = re.sub(r"[ \t]+", " ", txt.replace("\r", ""))
    up = t.upper()
    hdr = re.search(r"\bW[TS]IO\d+ PGTW (\d{6})", up)
    nr = re.search(r"WARNING NR (\d+)", up)
    if not nr: raise ValueError("no WARNING NR found")
    now_utc = datetime.now(timezone.utc)
    issued = ts(hdr.group(1), now_utc) if hdr else None
    # sections: warning position + each "NN HRS, VALID AT:" block
    marks = [(m.start(), m.group(0)) for m in re.finditer(r"WARNING POSITION:|\n\s*\d{1,3} HRS?,? VALID AT:", up)]
    if not marks: raise ValueError("no position sections found")
    ends = [m[0] for m in marks[1:]] + [len(up)]
    cut = re.search(r"\nREMARKS:|\n\s*\d\. NEXT WARNING|\nNEXT WARNING", up)
    secs = []
    for (s, name), e in zip(marks, ends):
        body = up[s:e]
        if cut and s < cut.start() < e: body = up[s:cut.start()]
        secs.append(body)
    out = []
    for body in secs:
        pos = re.search(r"(\d{6})Z\s*-+\s*(?:NEAR\s*)?(\d+\.?\d*)\s*([NS])\s+(\d+\.?\d*)\s*([EW])", body)
        wnd = re.search(r"MAX SUSTAINED WINDS\s*-\s*(\d+)\s*KT,?\s*GUSTS\s*(\d+)\s*KT", body)
        if not pos or not wnd: continue
        ref = issued or now_utc
        la = float(pos.group(2)) * (1 if pos.group(3) == "N" else -1)
        lo = float(pos.group(4)) * (1 if pos.group(5) == "E" else -1)
        rad = {}
        parts = list(re.finditer(r"RADIUS OF 0?(\d\d)\s*KT WINDS", body))
        for i, p in enumerate(parts):
            seg = body[p.end(): parts[i + 1].start() if i + 1 < len(parts) else len(body)]
            q = {m.group(2): int(m.group(1)) for m in re.finditer(r"(\d+)\s*NM\s*(NORTHEAST|SOUTHEAST|SOUTHWEST|NORTHWEST)\s*QUADRANT", seg)}
            rad[int(p.group(1))] = [q.get(k, 0) for k in ("NORTHEAST", "SOUTHEAST", "SOUTHWEST", "NORTHWEST")]
        out.append({"t": ts(pos.group(1), ref), "la": la, "lo": lo, "kt": int(wnd.group(1)), "g": int(wnd.group(2)),
                    "r34": rad.get(34, [0]*4), "r50": rad.get(50, [0]*4), "r64": rad.get(64, [0]*4)})
    if len(out) < 2: raise ValueError(f"only {len(out)} position sections parsed")
    nxt = re.search(r"NEXT WARNINGS? AT (\d{6})Z", up)
    nxt_dt = ts(nxt.group(1), issued or now_utc) if nxt else ((issued or out[0]["t"]) + timedelta(hours=6))
    return {"warning": int(nr.group(1)), "issued": issued or out[0]["t"] + timedelta(hours=3), "next": nxt_dt, "now": out[0], "fc": out[1:]}


def pt(p):
    return {"t": iso(p["t"]), "la": p["la"], "lo": p["lo"], "kt": p["kt"], "g": p["g"], "r34": p["r34"], "r50": p["r50"], "r64": p["r64"]}


def _rel(la, lo, ref):
    dx = (lo - ref[1]) * 111.32 * math.cos(math.radians((la + ref[0]) / 2)); dy = (la - ref[0]) * 110.6
    return math.hypot(dx, dy), (math.degrees(math.atan2(dx, dy)) + 360) % 360


def where(la, lo):
    """Distance/bearing from Laamu Kadhdhoo when within 250 km (the expected crossing), else from Male."""
    pts16 = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW']
    d, b = _rel(la, lo, KADH)
    name, step = "Laamu Kadhdhoo", 5
    if d > 250: d, b = _rel(la, lo, MALE); name, step = "Malé", 10
    return f"~{int(round(d / step) * step)} km {pts16[int((b + 11.25) // 22.5) % 16]} of {name}"


def main():
    txt = fetch()
    if not txt: warn("Could not fetch the JTWC warning; leaving the page unchanged."); return 0
    try: w = parse(txt)
    except Exception as e: warn(f"Could not parse the JTWC warning ({e}); leaving the page unchanged."); return 0
    html = open(HTML, encoding="utf-8").read()
    i = html.index("const LIVE="); j = html.index("\n", i)
    live = json.loads(html[i + 11: j].rstrip().rstrip(";"))
    cur = live["jtwc"]["warning"]
    if w["warning"] < cur: warn(f"Fetched warning {w['warning']} is older than {cur}; ignoring."); return 0
    J = live["jtwc"]
    if w["warning"] > cur:
        old = J["now"]; last = J["obs"][-1]["t"] if J["obs"] else ""
        if old["t"] > last:
            J["obs"].append({"t": old["t"], "la": old["la"], "lo": old["lo"], "kt": old["kt"]})
        J["obs"] = J["obs"][-60:]
    J.update({"warning": w["warning"], "issued": iso(w["issued"]), "next": iso(w["next"]), "now": pt(w["now"]), "fc": [pt(p) for p in w["fc"]]})
    live["ui"]["dist"] = where(w["now"]["la"], w["now"]["lo"])
    live["asof"] = iso(datetime.now(timezone.utc))
    new = "const LIVE=" + json.dumps(live, ensure_ascii=False) + ";"
    if html[i:j].rstrip() == new: log("no change"); return 0
    open(HTML, "w", encoding="utf-8").write(html[:i] + new + html[j:])
    log(f"updated: warning {w['warning']} ({iso(w['now']['t'])}), {w['now']['kt']} kt at {w['now']['la']}N {w['now']['lo']}E, {len(w['fc'])} forecast points")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        warn("Unexpected error, page left unchanged: " + traceback.format_exc().replace("\n", " | "))
        sys.exit(0)
