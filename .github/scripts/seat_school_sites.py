"""Take a Seat: official websites for school districts that have none on file (December 20, 2026).

The federal district directory (NCES) leaves the website blank for every district in some states (Nebraska, Idaho,
Louisiana, Alaska, Rhode Island) and for many in others. This takes the district's website from Wikidata (by its NCES
district ID) and otherwise tries the usual shapes of a district's domain (davidcityschools.org, davidcity.k12.ne.us,
dcps.org ...). A site is kept only when its own page names the district (its distinctive words) and reads as a school
district's site. Every request goes out as RevereSocietyBot.

Run: python3 seat_school_sites.py <data dir> <out.jsonl> [threads]       then      python3 seat_school_sites.py apply <data dir> <in.jsonl>
"""
import csv, html, io, json, os, re, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_crawl as C

UA = "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"
STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut",
          "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
          "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
          "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
          "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
          "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
          "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
          "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
GENERIC = r"public|schools?|school|district|unified|union|consolidated|community|county|city|independent|central|regional|" \
          r"joint|elementary|high|unit|area|local|exempted|village|township|cusd|cuhsd|usd|isd|sd|no|number|the|of|and|r|c|j|\d+"
SCHOOLY = re.compile(r"school|district|board of education|superintendent|students|enroll", re.I)
PRIVATE = re.compile(r"private|christian|catholic|montessori|classical|independent|academy|preparatory|prep school|nursery|"
                     r"preschool|day school|boarding|performing arts|tourism|visitor|guide|hotel|ferr(y|ies)|police jury|"
                     r"city of|town of|village of|county,|parish,|information hub|public services|report card", re.I)
SCHOOL_T = re.compile(r"district|schools|unified|\bsd\s?#?\d*\b|\busd\b|\bisd\b|\bsau\b|\bnsd\b|school (system|board|department)", re.I)
BAD = re.compile(r"domain (is )?for sale|buy this domain|parked|hugedomains|sedo\b|godaddy|coming soon|under construction|"
                 r"default page|welcome to nginx|it works|account suspended", re.I)


def key_words(name):
    w = re.sub(r"[^a-z0-9 ]+", " ", name.lower().replace("&", " and ").replace("-", " "))
    return [x for x in w.split() if not re.fullmatch(GENERIC, x)]


def guesses(name, st):
    w = key_words(name)
    if not w:
        return []
    s = st.lower()
    joined, first = "".join(w), w[0]
    nums = re.findall(r"\d+", name)
    ini = "".join(x[0] for x in w)
    out = [f"{joined}schools.org", f"{joined}publicschools.org", f"{joined}.k12.{s}.us", f"www.{joined}.k12.{s}.us",
           f"{joined}ps.org", f"{joined}schools.com", f"{joined}schools.net", f"{joined}.org", f"{joined}sd.org",
           f"{joined}isd.net", f"{joined}isd.org", f"{joined}k12.org", f"{joined}school.org", f"{joined}{s}.org",
           f"{joined}schools.us", f"{joined}.school"]
    if len(w) > 1:
        out += [f"{first}schools.org", f"{first}.k12.{s}.us", f"{ini}schools.org", f"{ini}ps.org"]
    for n in nums[:1]:
        out += [f"sd{n}.org", f"usd{n}.org", f"{joined}{n}.org", f"{joined}sd{n}.org", f"d{n}.org"]
    return list(dict.fromkeys(out))[:22]


def page(url):
    try:
        final, body, _ = C.get(url, "text/html")
        return final, body
    except Exception:
        return None, ""


def accept(url, name, st, strict=False):
    final, body = page(url)
    if not body or BAD.search(body[:30000]):
        return None
    t = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    title = html.unescape(re.sub(r"\s+", " ", t.group(1))).strip() if t else ""
    og = re.search(r'<meta[^>]+property=["\']og:site_name["\'][^>]+content=["\']([^"\']+)', body, re.I)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S | re.I)
    head = " ".join([title, html.unescape(og.group(1)) if og else "", html.unescape(re.sub(r"<[^>]+>", " ", h1.group(1))) if h1 else ""])
    if strict:                                       # a guessed domain must name the district in its own heading
        if PRIVATE.search(head) or not SCHOOL_T.search(head):
            return None
        hl = head.lower()
        if not any(re.search(r"\b" + re.escape(x) + r"\b", hl) for x in key_words(name)):
            return None
    text = html.unescape(re.sub(r"<[^>]+>", " ", body[:400000]))
    words = key_words(name)
    hay = (title + " " + text[:60000]).lower()
    if not words or not all(re.search(r"\b" + re.escape(x) + r"\b", hay) for x in words):
        return None
    if not SCHOOLY.search(title + " " + text[:20000]):
        return None
    if strict and not (re.search(r"\b" + st + r"\.?\s+\d{5}\b", text) or STATES[st].lower() in hay):
        return None
    if not (re.search(r"\b" + st + r"\b", text) or STATES[st].lower() in hay):
        return None
    final = final or url
    host = re.match(r"https?://[^/]+", final).group(0)
    site = final.split("?")[0] if host.endswith(("sites.google.com", "wixsite.com")) else host + "/"
    return {"site": site, "title": (title or head.strip())[:120]}


def run(data, out, threads=32):
    wd = {}
    try:
        q = "SELECT ?nces ?site WHERE { ?d wdt:P2483 ?nces . ?d wdt:P856 ?site . }"
        req = urllib.request.Request("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q}),
                                     headers={"User-Agent": UA, "Accept": "text/csv"})
        for r in csv.DictReader(io.StringIO(urllib.request.urlopen(req, timeout=180).read().decode())):
            wd.setdefault(r["nces"].zfill(7), r["site"])
    except Exception:
        pass
    jobs = []
    for f in sorted(os.listdir(os.path.join(data, "seat"))):
        if re.fullmatch(r"[A-Z]{2}\.json", f):
            for i, r in json.load(open(os.path.join(data, "seat", f)))["b"].items():
                if i[0] == "s" and (len(r) < 3 or not r[2]):
                    jobs.append((f[:2], i, r[1]))
    print(len(jobs), "districts with no site", flush=True)

    def one(j):
        st, i, name = j
        cands = ([wd[i[1:]]] if i[1:] in wd else []) + ["https://" + h for h in guesses(name, st)]
        for n, u in enumerate(cands):
            got = accept(u, name, st, strict=not (n == 0 and i[1:] in wd))
            if got:
                got.update({"k": f"{st}:{i}", "src": "wikidata" if u == cands[0] and i[1:] in wd else "guess"})
                return got
        return None
    with open(out, "w") as fo, ThreadPoolExecutor(threads) as ex:
        for n, row in enumerate(ex.map(one, jobs)):
            if row:
                fo.write(json.dumps(row) + "\n"); fo.flush()
            if n % 200 == 0:
                print(n, flush=True)


def apply(data, path):
    files, n, seen = {}, 0, {}
    try:
        GONE = json.load(open(os.path.join(data, "seat", "gone.json")))["gone"]
    except Exception:
        GONE = {}
    rows = [json.loads(l) for l in open(path)]
    for o in rows:                                   # one site for one district: a site two districts claim goes to neither
        seen[o["site"]] = seen.get(o["site"], 0) + 1
    for o in rows:
        if seen[o["site"]] > 1:
            continue
        st, i = o["k"].split(":")
        if st not in files:
            files[st] = json.load(open(os.path.join(data, "seat", f"{st}.json")))
        r = files[st]["b"].get(i)
        if r is None or (len(r) > 2 and r[2]):
            continue
        host = lambda u: re.sub(r"^https?://(www\.)?", "", u.lower()).split("/")[0]
        if host(o["site"]) == host((GONE.get(o["k"]) or [""])[0]):      # taken off as dead or hijacked
            continue
        r = (r + [""] * 3)
        r[2] = o["site"]
        while r and r[-1] in ("", None, []):
            r.pop()
        files[st]["b"][i] = r
        n += 1
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} school districts given a website")


if __name__ == "__main__":
    if sys.argv[1] == "apply":
        apply(sys.argv[2], sys.argv[3])
    else:
        run(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 32)
