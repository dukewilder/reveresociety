"""Take a Seat: who sits on every Pennsylvania borough, city, township and county board, from the state's own register
(December 20, 2026).

Every Pennsylvania municipality and county files a Report of Elected and Appointed Officials with the Department of
Community and Economic Development each January, and DCED publishes it statewide (Municipal Statistics, Local
Government Official Information). This reads that report as CSV and fills the members of each governing body
(mayor, president or chair, council members, supervisors, commissioners) by name and title, and the official website
where a record has none. Home addresses, phones and emails in the report are never kept.

The register wins over names read off a website: town sites list the county commissioners, the governor, and the president
beside their own council, and New Hope's card once carried all three. It wins only while it is current. Every row says when
the government last touched it, and Pennsylvania seats its local boards in January of even years, so a government that has
filed nothing since the last such January shows no names from it (Montgomery County's still named people out of office since 2023).

Run: python3 seat_pa_officials.py <data dir> [report.csv]    (fetches the report when no file is given)
seat_registers.py runs it every two weeks.
"""
import csv, datetime, html, http.cookiejar, io, json, os, re, sys, urllib.parse, urllib.request

UA = "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"
URL = "https://apps.dced.pa.gov/munstats-public/ReportInformation2.aspx?report=LocalOfficial_Excel"
SOURCE = "https://apps.dced.pa.gov/munstats-public/ReportInformation2.aspx?report=LocalOfficial_Excel"


def fetch():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", UA)]
    b = op.open(URL, timeout=90).read().decode("utf-8", "replace")
    f = {}
    for m in re.finditer(r'<input[^>]+type="hidden"[^>]*>', b):
        n, v = re.search(r'name="([^"]+)"', m.group(0)), re.search(r'value="([^"]*)"', m.group(0))
        if n:
            f[n.group(1)] = html.unescape(v.group(1)) if v else ""
    for k in ("ddCountyId", "ddMunicipalityTypeCode", "ddPoliticalAffiliation", "ddYearTermEnds", "ddSex"):
        f["ctl00$ContentPlaceHolder1$" + k] = "NULL"
    f.update({"ctl00$ContentPlaceHolder1$btnDisplay": "Display Report", "__EVENTTARGET": "", "__EVENTARGUMENT": ""})
    lb = re.search(r'<select[^>]*name="ctl00\$ContentPlaceHolder1\$lbRightOC"[^>]*>(.*?)</select>', b, re.S)
    offices = re.findall(r'value="([^"]*)"', lb.group(1)) if lb else []
    data = urllib.parse.urlencode(list(f.items()) + [("ctl00$ContentPlaceHolder1$lbRightOC", v) for v in offices]).encode()
    b2 = op.open(urllib.request.Request(URL, data=data), timeout=600).read().decode("utf-8", "replace")
    m = re.search(r'"ExportUrlBase":"([^"]+)"', b2)
    if not m:
        raise RuntimeError("no export link in the report page")
    exp = html.unescape(m.group(1).replace("\\u0026", "&"))
    return op.open(urllib.parse.urljoin(URL, exp + "CSV"), timeout=900).read().decode("utf-8-sig", "replace")


def works(u, name):
    """An address from the register goes on a card only when it opens today and the page names the place as a government."""
    from seat_crawl import TAKEN
    try:
        t = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=20).read(400000).decode("utf-8", "replace")
    except Exception:
        return False
    t = re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", t, flags=re.S | re.I)
    return bool(not TAKEN.search(t[:3000]) and re.search(re.escape(name), t, re.I) and re.search(r"borough|township|council|supervisors|city of|commissioners", t, re.I))


def norm(s):
    s = re.sub(r"^mt\b", "mount", s.lower().replace("&", "and").replace("'", "")).replace(" mt ", " mount ")
    s = re.sub(r"\b(boro|borough|twp|township|city|town|county|of|the|charter)\b|[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# the home rule counties that elect a council, and an executive or a hired manager, in place of three commissioners
COUNCIL = {"42003", "42045", "42049", "42077", "42079", "42095"}


def title(code, t, cls, council=False):
    if council:
        return {"01": "County Executive", "02": "County Council Chair"}.get(code, "County Council Member")
    if code == "01":
        return "Mayor" if cls != "Counties" else "County Executive"
    if code == "02":
        return {"Boroughs": "Council President", "Cities": "Council President", "Counties": "Chair, Board of Commissioners",
                "First Class Townships": "President, Board of Commissioners"}.get(cls, "Chair, Board of Supervisors")
    return {"Council Member": "Council Member", "Supervisor": "Supervisor", "Commissioner": "Commissioner"}.get(t, t)


def main(data, text, check=works):
    rows = list(csv.DictReader(io.StringIO(text)))
    path = os.path.join(data, "seat", "PA.json")
    d = json.load(open(path))
    cnty = {norm(r[1]): i[1:] for i, r in d["b"].items() if i[0] == "c"}          # "adams" -> "42001"
    idx = {}
    for i, r in d["b"].items():
        if i[0] == "c":
            idx[("Counties", norm(r[1]), i[1:])] = i
        elif i[0] == "m":
            idx[("Township", norm(r[1]), i[1:6])] = i
        elif i[0] == "p":
            for c in d["p"].get(i, []):
                idx[("Place", norm(r[1]), c[1:])] = i
    today = datetime.date.today()
    turn = lambda n: datetime.date(today.year - today.year % n - (n if today.year % n == 0 and today.month < 4 else 0), 1, 1)     # April gives everyone time to file
    people, sites, units, last = {}, {}, set(), {}
    squash = lambda x: x.replace(" ", "")
    for k, v in list(idx.items()):
        idx.setdefault((k[0], squash(k[1]), k[2]), v)
    for r in rows:
        code, cls = r["OFFICIAL_CODE"], r["MUNICIPALITY_CLASS"]
        c = cnty.get(norm(r["COUNTY_NAME"]))
        if not c:
            continue
        kind = "Counties" if cls == "Counties" else "Township" if "Township" in cls else "Place"
        n = norm(r["MUNICIPALITY_NAME"]) if kind != "Counties" else norm(r["COUNTY_NAME"])
        key = idx.get((kind, n, c)) or idx.get((kind, squash(n), c))
        if not key:
            continue
        units.add(key)
        if r.get("WEB_SITE", "").strip() and key not in sites:
            sites[key] = r["WEB_SITE"].strip()
        if not re.fullmatch(r"0[1-9]|1[0-8]", code or "") or not r["NAME"].strip():
            continue
        name = re.sub(r"\s+", " ", r["NAME"]).strip()
        if name.isupper() or name.islower():
            name = name.title()
        try:
            when = datetime.datetime.strptime(r["LAST_UPDATED_DATE"].split()[0], "%m/%d/%Y").date()
        except (KeyError, IndexError, ValueError):
            when = datetime.date(2000, 1, 1)
        last[key] = max(last.get(key, when), when)
        council = key[1:] in COUNCIL
        t = title(code, r["TITLE"].strip(), cls, council)
        people.setdefault(key, []).append((code, [name, t]))
    if len(people) < 2000:
        raise RuntimeError(f"only {len(people)} governments with officials; nothing changed")
    nm = ns = old = 0
    p = os.path.join(data, "seat", "gone.json")
    host = lambda u: re.sub(r"^www\.", "", re.sub(r"^https?://", "", u.lower()).split("/")[0])
    gone = {k[3:]: host(v[0]) for k, v in json.load(open(p))["gone"].items() if k[:3] == "PA:"} if os.path.exists(p) else {}
    fam = lambda x: re.sub(r"[^a-z]", "", re.sub(r"(,.*|\b(jr|sr|i+v?)\b\.?)", "", x.lower()))[-6:]
    for key, pp in people.items():
        rec = (d["b"][key] + [""] * 15)[:15]
        mem = [p for _, p in sorted(pp, key=lambda x: x[0])][:20]
        seated = turn(4 if key[0] == "c" and key[1:] not in COUNCIL else 2)        # county commissioners all start together, in leap years
        if last[key] >= seated and len(mem) > 1:
            if rec[14] != mem:
                rec[14] = mem
                rec[12] = rec[12] if host(rec[12]) == host(rec[2]) else ""        # a members page left from another site
                nm += 1
        elif rec[14]:
            theirs = {fam(m[0]) for m in mem}
            ours = {"Mayor", "Council President", "Council Member", "Supervisor", "Commissioner", "Chair, Board of Commissioners", "Chair, Board of Supervisors", "President, Board of Commissioners"}
            if all(p[1] in ours for p in rec[14]) and sum(fam(p[0]) in theirs for p in rec[14]) * 2 >= len(rec[14]):      # the old register's names; a roster read from the site stays
                rec[14] = ""
                old += 1
        site = sites.get(key, "")
        # the state's list often gives the engineer's, accountant's, or code inspector's address; the site has to carry the name (December 22, 2026)
        own = re.sub(r"[^a-z]", "", rec[1].lower())[:6] in re.sub(r"[^a-z]", "", re.sub(r"^https?://", "", site.lower()).split("/")[0])
        if own and not rec[2] and re.match(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?$", site) and not re.search(r"facebook|google|yahoo|gmail", site, re.I) and host(site) != gone.get(key):
            site = site if site.startswith("http") else "https://" + site.lower()
            if check(site, rec[1]):
                rec[2] = site
                ns += 1
        while rec and rec[-1] in ("", None, []):
            rec.pop()
        d["b"][key] = rec
    open(path, "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    return f"{len(units)} governments matched, {nm} rosters changed, {old} out of date and taken off, {ns} given a website"


if __name__ == "__main__":
    text = open(sys.argv[2], encoding="utf-8-sig").read() if len(sys.argv) > 2 else fetch()
    print(main(sys.argv[1], text))
