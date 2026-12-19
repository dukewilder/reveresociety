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

JUNK = re.compile(r"(?i)process server|attorney|law firm|insurance|realt|domain|hotel|news|wikipedia|for sale|apartments|church|school district")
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
        r[2] = o["site"]; put(st, i, r); n_site += 1

VEND = {"civicweb": "civicweb", "primegov": "primegov", "civicclerk": "civicclerk"}
VENDORS = {"legistar", "primegov", "escribe", "civicclerk", "granicus", "iqm2", "civicweb", "diligentoneplatform", "boardbook", "chicago"}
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

n_mt = 0
import datetime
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
        if any(m[0] >= today and not (len(m) > 5 and m[5]) for m in (r[10] or [])):
            continue
        r[10] = o["mt"]; put(st, i, r); n_mt += 1

for st, d in files.items():
    open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
print(f"{n_site} sites, {n_ten} portals, {n_mt} given meetings")
