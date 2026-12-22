"""Apply the December 19, 2026 discovery passes to data/seat: found official sites (seat_find_sites.py), meeting-service
portals matched to governments (tenants), and meetings read from those portals.
Run: python3 tools/seat_misc_apply.py <data dir> [--sites f.jsonl ...] [--tenants tenants_ok.json] [--reads vendor_read.jsonl]"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_find_sites as F

data = sys.argv[1]
args = sys.argv[2:]
def opt(name):
    out, on = [], False
    for a in args:
        if a.startswith("--"):
            on = a == name
        elif on:
            out.append(a)
    return out

files = {}
def rec(k):
    st, i = k.split(":", 1)
    if st not in files:
        files[st] = json.load(open(os.path.join(data, "seat", f"{st}.json")))
    r = files[st]["b"].get(i)
    return (st, i, (r + [""] * 15)[:15]) if r is not None else None
def put(st, i, r):
    while r and r[-1] in ("", None, []):
        r.pop()
    files[st]["b"][i] = r

_names = {}
def same_name(st, i, r):
    if st not in _names:
        c = {}
        for j, q in files[st]["b"].items():
            if j[0] == "m":
                key = (q[0], re.sub(r"[^a-z0-9]", "", q[1].lower()))
                c[key] = c.get(key, 0) + 1
        _names[st] = c
    return _names[st].get((r[0], re.sub(r"[^a-z0-9]", "", r[1].lower())), 0) > 1

JUNK = re.compile(r"(?i)process server|attorney|law firm|insurance|realt|domain|hotel|news|wikipedia|for sale|apartments|church|school district")
try:
    GONE = json.load(open(os.path.join(data, "seat", "gone.json")))["gone"]      # sites taken off: dead, hijacked, or someone else's
except Exception:
    GONE = {}
n_site = 0
for f in opt("--sites"):
    for l in open(f):
        o = json.loads(l)
        if not o.get("site"):
            continue
        x = rec(o["k"])
        if not x or x[2][2]:
            continue
        st, i, r = x
        t, host = o.get("title", ""), re.sub(r"^https?://", "", o["site"]).split("/")[0].lower()
        other = [a for a, nm in F.STATES.items() if a != st and (re.search(r"\b" + nm + r"\b", t) or re.search(r"[,(]\s*" + a + r"\b", t))]
        hs = re.search(r"(?:co|twp|township|county|city)(" + "|".join(a.lower() for a in F.STATES) + r")\.(?:gov|org|com|us)$", host)
        if other or JUNK.search(t) or (hs and hs.group(1).upper() != st):
            continue
        if i[0] == "m" and same_name(st, i, r):     # another town of this name in the state: title or address names the county
            cn = re.sub(r"[^a-z]", "", re.sub(r"(?i)\b(county|parish)\b", "", (files[st]["b"].get("c" + i[1:6]) or ["", ""])[1]).lower())
            if not cn or (cn not in host.replace("-", "") and cn not in re.sub(r"[^a-z]", "", t.lower())):
                continue
        if host.removeprefix("www.") == re.sub(r"^https?://(www\.)?", "", (GONE.get(o["k"]) or [""])[0].lower()).split("/")[0]:
            continue
        r[2] = o["site"]; put(st, i, r); n_site += 1

VEND = {"civicweb": "civicweb", "primegov": "primegov", "civicclerk": "civicclerk"}
VENDORS = {"legistar", "primegov", "escribe", "civicclerk", "granicus", "iqm2", "civicweb", "diligentoneplatform", "boardbook", "chicago",
           "boarddocs", "eboardsolutions"}
n_ten = 0
for f in opt("--tenants"):
    for v, t, url, c, title, sts in json.load(open(f)):
        x = rec(f"{c[0]}:{c[1]}")
        if not x:
            continue
        st, i, r = x
        if r[9] or (r[4] in VENDORS and r[4] != VEND[v]):
            continue
        r[3], r[4] = url, VEND[v]; put(st, i, r); n_ten += 1

n_v = 0
lf = os.path.join(data, "seat", "legistar.json")
reg = json.load(open(lf)) if opt("--vend") else None
for f in opt("--vend"):                 # meeting services the governments' own pages link to (seat_sched.py "vend")
    for l in open(f):
        o = json.loads(l)
        v = o.get("vend") or ""
        if not v:
            continue
        x = rec(o["k"])
        if not x:
            continue
        st, i, r = x
        if r[9] or r[4] in VENDORS:
            continue
        host = re.sub(r"^https?://", "", v).split("/")[0].lower()
        if "boarddocs" in v:
            r[3], r[4] = v.rstrip("/") + "/Public", "boarddocs"
        elif "boardbook" in v:
            r[3], r[4] = v, "boardbook"
        elif re.search(r"civicweb\.net|diligentoneplatform", host):
            r[3], r[4] = f"https://{host}/Portal/", "civicweb"
        elif host.endswith(".legistar.com"):
            c = host.split(".")[0]
            if c in ("www", "webapi") or c in reg.get("c", {}).values():
                continue
            r[3], r[4] = f"https://{host}/Calendar.aspx", "legistar"
            reg.setdefault("c", {})[o["k"]] = c
        elif host.endswith(".primegov.com"):
            r[3], r[4] = f"https://{host}/public/portal", "primegov"
        elif "civicclerk" in host:
            r[3], r[4] = f"https://{host.replace('.portal.', '.').split('.')[0]}.portal.civicclerk.com/", "civicclerk"
        elif "granicus.com/ViewPublisher" in v:
            r[3], r[4] = v, "granicus"
        elif host.endswith(".iqm2.com"):
            r[3], r[4] = f"https://{host}/Citizens/Calendar.aspx", "iqm2"
        elif "escribemeetings" in host:
            r[3], r[4] = f"https://{host}/", "escribe"
        elif "eboardsolutions" in host:
            r[3], r[4] = v, "eboardsolutions"
        else:
            continue
        put(st, i, r); n_v += 1
if reg is not None:
    open(lf, "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")) + "\n")
print(f"{n_v} meeting services from the governments' own pages")

n_g = 0
import datetime
today_d = datetime.date.today()
if opt("--granicus"):
    import seat_legistar as LG
    lf = os.path.join(data, "seat", "legistar.json")
    reg = json.load(open(lf))
    for f in opt("--granicus"):          # Granicus feeds (seat_granicus.py): link, posted meetings, the body's pattern
        rows = json.load(open(f)) if f.endswith(".json") else [json.loads(l) for l in open(f)]
        for o in rows:
            x = rec(o["k"])
            if not x:
                continue
            st, i, r = x
            if r[9] or (r[4] in VENDORS and r[4] != "granicus") or o["k"] in reg.get("c", {}):
                continue
            r[3], r[4] = o.get("link") or r[3], "granicus"
            if o.get("rule") and re.fullmatch(r"(?i)(regular |city |town |village )*(council |board )?(meeting|session)s?",
                                              o["rule"][0].strip()):    # "Regular Meeting" names no body: name it by its kind
                o["rule"][0] = {"c": "County board", "s": "School board"}.get(i[0], "Town board" if i[0] == "m" else "City council")
            if o.get("rule"):
                reg.setdefault("s", {})[o["k"]] = o["rule"]
            mt = o.get("mt") or (LG.project(o["rule"], "", today_d, link=r[3], flag=2) if o.get("rule") else [])
            real = [m for m in (r[10] or []) if m[0] >= today_d.isoformat() and not (len(m) > 5 and m[5]) and "granicus" not in (m[3] or "")]
            if mt and not real:
                r[10] = mt
            put(st, i, r); n_g += 1
    open(lf, "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")) + "\n")
print(f"{n_g} Granicus feeds")

n_mt = 0
today = datetime.date.today().isoformat()
for f in opt("--reads"):
    for l in open(f):
        o = json.loads(l)
        if not o.get("mt"):
            continue
        x = rec(o["k"])
        if not x:
            continue
        st, i, r = x
        host = lambda u: re.sub(r"^https?://", "", u or "").split("/")[0]
        same = {host(m[3]) for m in o["mt"]}
        if any(m[0] >= today and not (len(m) > 5 and m[5]) and host(m[3]) not in same for m in (r[10] or [])):
            continue                     # meetings read from another source stand; the same service's newer read replaces its own
        r[10] = o["mt"]; put(st, i, r); n_mt += 1

for st, d in files.items():
    open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
print(f"{n_site} sites, {n_ten} portals, {n_mt} given meetings")
if opt("--sites"):                   # a site handed to several same-named towns goes back (seat_site_dedupe.py)
    import seat_site_dedupe
    seat_site_dedupe.main(data)
