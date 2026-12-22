"""Take a Seat: registers a whole state keeps (December 22, 2026). One read covers every government in the state.

  ri  Rhode Island's Department of State lists every public body's posted meetings on one page (the Open Meetings Act sends them there).
  ut  Utah's Public Notice Website holds every public body's notices. It is read by ZIP code, one small request each.
  la  Louisiana's Secretary of State publishes every elected official in each parish as a CSV: police jurors and parish councils, mayors,
      aldermen and city councils, and school boards. Only the name, the office, and the district are used. The file's home addresses,
      phone numbers, and personal details are never kept.

  pa  Pennsylvania's Department of Community and Economic Development keeps the officials every county, city, borough, and township files
      with it (seat_pa_officials.py). Names and titles only.

  python3 seat_registers.py <data dir> [ri] [ut] [la] [pa]      no names runs ri and ut every time, la when its last read is a week old,
                                                                and pa when its last read is two weeks old
"""
import csv, datetime, html, io, json, os, re, sys, time, urllib.parse, urllib.request

UA = "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"
TODAY = datetime.date.today()
RI = "https://opengov.sos.ri.gov/OpenMeetings"
RI_BODY = "https://opengov.sos.ri.gov/OpenMeetingsPublic/OpenMeetingDashboard?subtopmenuId=201&EntityID="
UT = "https://www.utah.gov/pmn/"
LA = "https://voterportal.sos.la.gov/electedofficials"


def get(u, head=None, timeout=60):
    for i in range(3):
        try:
            r = urllib.request.Request(u, headers={"User-Agent": UA, **(head or {})})
            return urllib.request.urlopen(r, timeout=timeout).read().decode("utf-8-sig", "replace")
        except Exception as e:
            err = e; time.sleep(3 * (i + 1))
    raise err


def clock(h, m):
    return ("noon" if (h, m) == (12, 0) else f"{h % 12 or 12}{':%02d' % m if m else ''} {'a.m.' if h < 12 else 'p.m.'}")


OTHER = re.compile(r"planning|zoning|youth|student|arts|historic|heritage|appeal|adjust|equaliz|librar|airport|agency|authority|weed|fair\b|touris|travel|justice|coordinat|"
                   r"aging|senior|advis|health|governments|emergenc|parks|recreation|trail|tree|water|sewer|utilit|transport|redevelop|building|econom|safety|audit|"
                   r"cemetery|service (district|area)|special|committee|task force|foundation|housing|disab|veteran|ethic|canvass|substance|children|community council", re.I)


def key(n):
    n = html.unescape(n).lower().replace("saint ", "st. ").replace("&", "and")
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def merge(rec, rows, src):
    """Put a register's meetings with the ones already on file. The register's own earlier rows go first, so a canceled meeting leaves."""
    while len(rec) < 15:
        rec.append("")
    old = [m for m in (rec[10] or []) if src not in (m[3] or "")]
    posted = [m for m in old if not (len(m) > 5 and m[5]) and m[0] >= TODAY.isoformat()]
    if not rows:
        rec[10] = old or ""
        return False
    t = lambda m: re.sub(r"\W|(?<=\d)00(?=[ap]m)", "", (m[1] or "").lower().replace(":00", ""))
    timed = {m[0] for m in rows if m[1]}
    posted = [m for m in posted if m[1] or m[0] not in timed]        # a bare date gives way to the same day with its hour
    have = {(m[0], t(m)) for m in posted}
    new = [r for r in rows if (r[0], t(r)) not in have and not (not r[1] and any(m[0] == r[0] for m in posted))]
    rec[10] = sorted(posted + new, key=lambda m: m[0])[:8]
    return True


def ri(data):
    p = os.path.join(data, "seat", "RI.json"); d = json.load(open(p)); B = d["b"]
    t = get(RI); t = t[t.find("lstUpcomingMeetings"):]
    town = {key(r[1]): i for i, r in B.items() if i[0] in "pm"}
    school = {re.sub(r" (regional |elementary )?school district$", "", key(r[1])): i for i, r in B.items() if i[0] == "s"}
    got, n = {}, 0
    for ent, name, when in re.findall(r"EntityID=(\d+)&(?:amp;)?MeetingID=\d+'><span>(.*?)</span>.*?none;'>(\d{12})", t, re.S):
        name = re.sub(r"\s+", " ", html.unescape(name)).strip(); n += 1
        m = re.fullmatch(r"(.+?) (Town|City) Council", name)
        rid = town.get(key(m.group(1))) if m else None
        if not rid:
            m = re.fullmatch(r"(.+?)(?: Regional)? School (?:Committee|Board)", name)
            rid = school.get(key(m.group(1))) if m else None
        if rid:
            w = datetime.datetime.strptime(when, "%Y%m%d%H%M")
            got.setdefault(rid, []).append([w.date().isoformat(), clock(w.hour, w.minute) if w.hour >= 6 else "", name, RI_BODY + ent, ""])
    if n < 50:
        raise RuntimeError(f"only {n} meetings on the page; nothing changed")
    k = sum(merge(r, got.get(i, []), "opengov.sos.ri.gov") for i, r in B.items())
    json.dump(d, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    return f"{n} meetings in the state, {k} governments with theirs"


def ut(data):
    """The whole ZIP list once a week. On other days only the ZIPs that between them reach every government with a notice."""
    from concurrent.futures import ThreadPoolExecutor
    p = os.path.join(data, "seat", "UT.json"); d = json.load(open(p)); B = d["b"]
    reg = os.path.join(data, "seat", "registers.json"); s = json.load(open(reg)) if os.path.exists(reg) else {}
    full = not s.get("utz") or (TODAY - datetime.date.fromisoformat(s.get("ut", "2000-01-01"))).days >= 7
    zips = [z for f in ("840", "841", "842", "843", "844", "845", "846", "847") if os.path.exists(os.path.join(data, "seat", "zip", f + ".json"))
            for z in json.load(open(os.path.join(data, "seat", "zip", f + ".json")))]
    if len(zips) < 100:
        raise RuntimeError("no ZIP list")
    if not full:
        zips = s["utz"]

    def read(z):
        try:
            j = json.loads(get(UT + "getUpcomingNotices.json?" + urllib.parse.urlencode({"zipOrCity": z, "listSize": 500}), {"X-Requested-With": "XMLHttpRequest"}, 30))
            return z, j.get("noticeDtoList") or []
        except Exception:
            return z, None

    seen, bad, reach = {}, 0, {}
    with ThreadPoolExecutor(4) as ex:
        for z, L in ex.map(read, zips):
            if L is None:
                bad += 1
                continue
            for x in L:
                seen[x["noticeId"]] = x
            reach[z] = {x["entityName"] for x in L}
    if bad > len(zips) / 10:
        raise RuntimeError(f"{bad} of {len(zips)} reads failed; nothing changed")
    if full:
        left, pick = set().union(*reach.values()), []
        while left:
            z = max(reach, key=lambda k: len(reach[k] & left)); pick.append(z); left -= reach[z]
        s["utz"], s["ut"] = pick, TODAY.isoformat(); json.dump(s, open(reg, "w"))
    muni = {}
    for i, r in B.items():
        if i[0] in "pm":
            muni[key(r[1])] = i
    cty = {key(r[1]): i for i, r in B.items() if i[0] == "c"}
    school = {re.sub(r" school district$", "", key(r[1])): i for i, r in B.items() if i[0] == "s"}
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("America/Denver")
    except Exception:
        tz = datetime.timezone(datetime.timedelta(hours=-7))
    got = {}
    for x in seen.values():
        ent, body, title = html.unescape(x["entityName"]).strip(), html.unescape(x["publicBodyName"]).strip(), html.unescape(x["meetingTitle"] or "").strip()
        w = datetime.datetime.fromtimestamp(int(x["meetingStartTime"]) / 1000, tz)
        if not (TODAY <= w.date() <= TODAY + datetime.timedelta(days=75)) or w.hour < 6 or re.search(r"cancel|vacanc|annual (meeting )?(notice|schedule)|meeting schedule|20\d\d schedule", title, re.I):
            continue
        g, e = x["governmentType"], key(ent)
        if OTHER.search(body):
            continue
        if g == "Municipality" and re.search(r"council|commission(?!er)|board of trustees|town board|mayor", body, re.I):
            rid = muni.get(re.sub(r"^(city|town) of | (city|town)$", "", e)) or muni.get(e)
        elif g == "County" and re.search(r"council|commission", body, re.I):
            rid = cty.get(e) or cty.get(e + " county")
        elif g == "Public School" and re.search(r"board", body, re.I):
            rid = school.get(re.sub(r" (school )?district$", "", e))
        else:
            continue
        if rid:
            what = body if re.search(re.escape(ent.split()[0]), body, re.I) else re.sub(r"\b(\w+) \1\b", r"\1", f"{ent} {body}")
            got.setdefault(rid, []).append([w.date().isoformat(), clock(w.hour, w.minute), what[:90], f"{UT}sitemap/notice/{x['noticeId']}.html", ", ".join(v for v in (x["meetingAddress1"], x["meetingCity"]) if v)[:90]])
    for i in got:                       # one line a sitting: work sessions and notices of the same evening fold together
        by = {}
        for r in sorted(got[i]):
            by.setdefault(r[0], r)
        got[i] = list(by.values())
    k = sum(merge(r, got.get(i, []), "utah.gov/pmn") for i, r in B.items())
    json.dump(d, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    return f"{len(seen)} notices from {len(zips)} ZIPs ({bad} unread), {k} governments with theirs"


ROLE = {"mayor": "Mayor", "alderman": "Alderman", "councilman": "Council member", "council member": "Council member", "councilwoman": "Council member",
        "police juror": "Police juror", "member of school board": "Board member", "parish president": "Parish president", "mayor-president": "Mayor-President",
        "commissioner": "Commissioner", "president": "President"}


def la(data):
    p = os.path.join(data, "seat", "LA.json"); d = json.load(open(p)); B = d["b"]
    muni, par, school = {}, {}, {}
    for i, r in B.items():
        if i[0] == "p": muni[key(r[1])] = i
        elif i[0] == "c": par[re.sub(r" parish$", "", key(r[1]))] = i
        elif i[0] == "s": school[re.sub(r"( parish| city| community)? school district$", "", key(r[1])) + ("" if "parish" in r[1].lower() else " city")] = i
    got, files, sites = {}, 0, {}
    idx = get(LA + "/Parish/Index", {"X-Requested-With": "XMLHttpRequest"})
    opts = [(v, key(n)) for v, n in re.findall(r'<option value="(\d+)">([^<]+)</option>', idx) if v != "0"]
    if len(opts) < 60:
        raise RuntimeError(f"{len(opts)} parishes on the list; nothing changed")
    for v, pn in opts:
        rows = list(csv.DictReader(io.StringIO(get(f"{LA}/Parish/Export?parishId={v}")), skipinitialspace=True)); files += 1; time.sleep(0.5)
        for r in rows:
            r = {(k or "").strip(): (x or "").strip() for k, x in r.items() if isinstance(x, str)}
            of, de = re.sub(r"\s+", " ", r.get("OfficeTitle", "")).lower(), re.sub(r"\s+", " ", r.get("OfficeTitleDescription", ""))
            of = re.sub(r"council ?(?:member|man|woman|person)s?\b", "council member", of)
            nick = re.search(r"'([A-Za-z. -]{3,})'", r.get("FirstName", ""))
            name = f"{nick.group(1) if nick else r.get('FirstName', '')} {r.get('LastName', '')} {r.get('Suffix', '')}".strip()
            name = re.sub(r"\s+", " ", re.sub(r"'[^']*\d[^']*'", "", name)).strip()
            if len(name.split()) < 2:
                continue
            role = next((ROLE[k] for k in ROLE if of == k or of.startswith(k)), "")
            seat = (re.match(r"((?:District|Division|Ward|Seat|At[- ]Large)[^,]*)", de) or ["", ""])[1].strip()
            place = re.search(r"(?:City|Town|Village|Municipality) of ([^,]+)$", de)
            rid = None
            if place and role in ("Mayor", "Alderman", "Council member", "Commissioner", "President"):
                rid = muni.get(key(place.group(1)))
            elif of.startswith("member of school board"):
                c = re.search(r"([A-Z][\w. ]+?)(?: City)? School Board|City of ([A-Z][\w. ]+)", de)
                rid = school.get(key(c.group(1) or c.group(2)) + " city") if c else school.get(pn)
            elif of.startswith("police juror") or (not place and re.search(r"parish (council|president|commission)|council ?(man|member)|commissioner|mayor-president|metro", of + " " + de.lower()) and "department" not in de.lower()):
                rid = par.get(pn)
            if rid and role and not re.search(r"vacan", name, re.I):
                got.setdefault(rid, []).append([name, f"{role}, {seat}" if seat else role])
    if sum(map(len, got.values())) < 800:
        raise RuntimeError(f"only {sum(map(len, got.values()))} officials matched; nothing changed")
    order = {"Mayor-President": 0, "Parish president": 0, "Mayor": 0, "President": 0}
    for i, L in got.items():
        r = B[i]
        while len(r) < 15: r.append("")
        uniq = []; [uniq.append(x) for x in sorted(L, key=lambda x: (order.get(x[1].split(",")[0], 1), [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", x[1])])) if x not in uniq]
        if len(uniq) < 2 and r[14] and len(r[14]) > 1:
            continue
        r[14] = uniq
        r[12] = r[12] or LA
    reg = os.path.join(data, "seat", "registers.json"); s = json.load(open(reg)) if os.path.exists(reg) else {}
    s["la"] = TODAY.isoformat(); json.dump(s, open(reg, "w"))
    json.dump(d, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    return f"{files} parishes, {sum(map(len, got.values()))} officials on {len(got)} governments"


def pa(data):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_pa_officials
    msg = seat_pa_officials.main(data, seat_pa_officials.fetch())
    reg = os.path.join(data, "seat", "registers.json"); s = json.load(open(reg)) if os.path.exists(reg) else {}
    s["pa"] = TODAY.isoformat(); json.dump(s, open(reg, "w"))
    return msg


def main(data, only=()):
    reg = os.path.join(data, "seat", "registers.json"); last = json.load(open(reg)) if os.path.exists(reg) else {}
    due = lambda k, days: (TODAY - datetime.date.fromisoformat(last.get(k, "2000-01-01"))).days >= days
    out = []
    for n, fn, go in (("ri", ri, True), ("ut", ut, True), ("la", la, due("la", 7)), ("pa", pa, due("pa", 14))):
        if (only and n not in only) or (not only and not go):
            continue
        try:
            out.append(f"{n}: {fn(data)}")
        except Exception as e:
            out.append(f"{n}: kept as it was ({str(e)[:120]})")
    return "; ".join(out)


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else "data", sys.argv[2:]))
