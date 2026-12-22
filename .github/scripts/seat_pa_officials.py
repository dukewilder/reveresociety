"""Take a Seat: who sits on every Pennsylvania borough, city, township and county board, from the state's own register
(December 20, 2026).

Every Pennsylvania municipality and county files a Report of Elected and Appointed Officials with the Department of
Community and Economic Development each January, and DCED publishes it statewide (Municipal Statistics, Local
Government Official Information). This reads that report as CSV and fills the members of each governing body
(mayor, president or chair, council members, supervisors, commissioners) by name and title, and the official website
where a record has none. Home addresses, phones and emails in the report are never kept.

Run: python3 seat_pa_officials.py <data dir> [report.csv]    (fetches the report when no file is given)
"""
import csv, html, http.cookiejar, io, json, os, re, sys, urllib.parse, urllib.request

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
        raise SystemExit("no export link in the report page")
    exp = html.unescape(m.group(1).replace("\\u0026", "&"))
    return op.open(urllib.parse.urljoin(URL, exp + "CSV"), timeout=900).read().decode("utf-8-sig", "replace")


def norm(s):
    s = s.lower().replace("&", "and")
    s = re.sub(r"\b(boro|borough|twp|township|city|town|county|of|the|charter)\b|[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def title(code, t, cls):
    if code == "01":
        return "Mayor" if cls != "Counties" else "County Executive"
    if code == "02":
        return {"Boroughs": "Council President", "Cities": "Council President", "Counties": "Chair, Board of Commissioners",
                "First Class Townships": "President, Board of Commissioners"}.get(cls, "Chair, Board of Supervisors")
    return {"Council Member": "Council Member", "Supervisor": "Supervisor", "Commissioner": "Commissioner"}.get(t, t)


def main(data, text):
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
    people, sites, units = {}, {}, set()
    for r in rows:
        code, cls = r["OFFICIAL_CODE"], r["MUNICIPALITY_CLASS"]
        c = cnty.get(norm(r["COUNTY_NAME"]))
        if not c:
            continue
        kind = "Counties" if cls == "Counties" else "Township" if "Township" in cls else "Place"
        key = idx.get((kind, norm(r["MUNICIPALITY_NAME"]) if kind != "Counties" else norm(r["COUNTY_NAME"]), c))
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
        people.setdefault(key, []).append((code, [name, title(code, r["TITLE"].strip(), cls)]))
    nm = ns = 0
    for key, pp in people.items():
        rec = (d["b"][key] + [""] * 15)[:15]
        mem = [p for _, p in sorted(pp, key=lambda x: x[0])][:12]
        if mem and not rec[14]:              # a roster read from the government's own pages stands
            rec[14] = mem
            nm += 1
        site = sites.get(key, "")
        # the state's list often gives the engineer's, accountant's, or code inspector's address; the site has to carry the name (December 22, 2026)
        own = re.sub(r"[^a-z]", "", rec[1].lower())[:6] in re.sub(r"[^a-z]", "", re.sub(r"^https?://", "", site.lower()).split("/")[0])
        if own and not rec[2] and re.match(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?$", site) and not re.search(r"facebook|google|yahoo|gmail", site, re.I):
            rec[2] = site if site.startswith("http") else "https://" + site.lower()
            ns += 1
        while rec and rec[-1] in ("", None, []):
            rec.pop()
        d["b"][key] = rec
    open(path, "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{len(units)} Pennsylvania governments matched, {nm} given members, {ns} given a website")


if __name__ == "__main__":
    text = open(sys.argv[2], encoding="utf-8-sig").read() if len(sys.argv) > 2 else fetch()
    main(sys.argv[1], text)
