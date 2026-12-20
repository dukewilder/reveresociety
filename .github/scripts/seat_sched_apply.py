"""Apply seat_sched.py's findings: stated schedules into data/seat/legistar.json "s" (projected into dates every night),
members where none are on file, and the schedule's page as the meetings link where none is on file.
Run: python3 tools/seat_sched_apply.py <data dir> <sched.jsonl> [more.jsonl ...]"""
import json, os, re, sys, datetime, urllib.parse
GENERIC = {"City council", "Town council", "Village board", "Borough council", "Township board", "County commission", "Parish council",
           "Council", "Board"}
BODY_URL = re.compile(r"(?i)(select[-_ ]?board|board[-_]of[-_](?:trustees|selectmen|supervisors|commissioners|aldermen|education|directors)|"
                      r"(?:city|town|village|borough|county|township)[-_](?:council|commission|board)|school[-_]board|commissioners[-_]court|"
                      r"fiscal[-_]court|police[-_]jury|board[-_]of[-_]chosen[-_]freeholders)")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_legistar as L

data = sys.argv[1]
found = {}
for f in sys.argv[2:]:
    for l in open(f):
        try:
            o = json.loads(l)
        except Exception:
            continue
        cur = found.get(o["k"])
        if not cur or (o.get("rule") and not cur.get("rule")) or (o.get("pp") and not cur.get("pp")):
            found[o["k"]] = {**(cur or {}), **{k: v for k, v in o.items() if v}}
lf = os.path.join(data, "seat", "legistar.json")
reg = json.load(open(lf))
try:
    hand = set(l.split(" ~ ")[0][4:] for l in open(os.path.join(os.path.dirname(__file__), "..", "data_src", "legistar_rules.txt"))
               if l.startswith("rec:"))
except OSError:                       # run from the site repository's copy: the hand-set schedules are already in "s"
    hand = set(reg.get("s", {}))
files, today = {}, datetime.date.today()
n_rule = n_pp = n_mt = 0
for k, o in found.items():
    st, i = k.split(":", 1)
    if st not in files:
        p = os.path.join(data, "seat", f"{st}.json")
        if not os.path.exists(p):
            continue
        files[st] = json.load(open(p))
    r0 = files[st]["b"].get(i)
    if r0 is None:
        continue
    r = (r0 + [""] * 15)[:15]
    if r[9]:
        continue
    if o.get("src") and not (r[2] or r[3]):
        continue                         # read from a site this government no longer has (seat_site_dedupe.py took it back)
    if o.get("rule") and re.search(r"(?i)junior|youth|student|teen|senior|planning|zoning", o["rule"][0]):
        o["rule"] = None
    if o.get("rule") and isinstance(o["rule"][2], int) and o["rule"][2] >= 5:
        o["rule"] = None                     # a weekend: an event read as a meeting, not the body's schedule
    if o.get("rule") and "\n" in o["rule"][0]:
        o["rule"][0] = [x.strip() for x in o["rule"][0].split("\n") if x.strip()][-1]
    if o.get("rule") and o["rule"][0] in GENERIC and o.get("src"):    # name the body from its own page's address
        u = BODY_URL.search(urllib.parse.urlsplit(o["src"]).path)
        if u:
            o["rule"][0] = re.sub(r"[-_]+", " ", u.group(0)).strip().capitalize().replace(" of trustees", " of Trustees")
    if o.get("rule") and k not in hand and k not in reg.get("c", {}):
        reg.setdefault("s", {})[k] = o["rule"]; n_rule += 1
        if o.get("src") and not r[3]:
            r[3] = o["src"]
        if not any(m[0] >= today.isoformat() and not (len(m) > 5 and m[5]) for m in (r[10] or [])):
            mt = L.project(o["rule"], "", today, link=o.get("src") or r[3] or r[2], flag=1)
            if mt:
                r[10] = mt; n_mt += 1
    if o.get("pp") and not r[14]:
        r[14], r[12] = o["pp"], r[12] or o.get("mb", ""); n_pp += 1
    while r and r[-1] in ("", None, []):
        r.pop()
    files[st]["b"][i] = r
for st, d in files.items():
    open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
open(lf, "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")) + "\n")
print(f"{len(found)} read, {n_rule} schedules, {n_mt} given dates, {n_pp} rosters")
