"""Take a Seat: find official websites for governments that have none on file (December 19, 2026).

Guesses the usual domain shapes (wheelingtownship.org, townofx.org, xtwp.com, x-pa.gov, co.x.st.us ...), keeps the ones
that resolve and answer, and accepts a site only when its own page names the place, its kind (Township, Borough, Town,
City, Village, County), and its state, plus its county when another place of the same name shares the state.
Writes one line per accepted site: {"k": "ST:id", "site": url, "title": page title}.
Run: python3 seat_find_sites.py <data dir> <population csv> <out.jsonl> [min population] [threads]
"""
import csv, html, json, os, re, socket, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
          "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
          "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
          "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
          "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
          "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
          "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
          "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
          "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PARKED = re.compile(r"domain registration|domain (is )?for sale|buy this domain|parked|godaddy|hugedomains|sedo|this domain|coming soon|"
                    r"under construction|index of /|default page|welcome to nginx|it works", re.I)


def words(name):
    n = re.sub(r"\b(city|town|village|borough|township|charter|county|parish|municipality|of|the|plantation|gore|grant)\b", " ", name.lower())
    n = n.replace("saint ", "st ").replace("&", "and")
    return re.sub(r"[^a-z0-9 ]+", "", n).split()


def guesses(name, kind, st):
    w = words(name)
    if not w:
        return []
    n, h, s = "".join(w), "-".join(w), st.lower()
    k = kind.lower().replace("charter ", "")
    tl = ["org", "com", "gov", "us", "net"]
    out = []
    if k == "township":
        out += [f"{n}township.{t}" for t in tl] + [f"{n}twp.{t}" for t in tl] + [f"{h}-township.org", f"{h}-township.com",
                f"{n}township{s}.org", f"{n}township{s}.gov", f"{n}township{s}.com", f"{n}twp{s}.org", f"{n}twp{s}.com",
                f"{n}twp{s}.gov", f"twp.{n}.{s}.us", f"{n}-twp.org", f"{n}-twp.com", f"{n}{s}.gov", f"townshipof{n}.org", f"townshipof{n}.com"]
    elif k == "borough":
        out += [f"{n}borough.{t}" for t in tl] + [f"{n}boro.{t}" for t in ("org", "com", "net", "us")] + [f"boroughof{n}.org",
                f"boroughof{n}.com", f"{n}borough{s}.org", f"{n}borough{s}.gov", f"{n}boro{s}.org", f"{n}{s}.gov", f"{n}{s}.org"]
    elif k == "county":
        out += [f"{n}county.{t}" for t in tl] + [f"{n}county{s}.gov", f"{n}county{s}.org", f"{n}county{s}.com", f"{n}co.org",
                f"{n}co.com", f"{n}co{s}.gov", f"{n}co{s}.org", f"co.{n}.{s}.us", f"{n}{s}.gov", f"{n}countygov.com", f"{n}countygov.org"]
    else:
        pre = {"town": "townof", "village": "villageof"}.get(k, "cityof")
        out += [f"{pre}{n}.{t}" for t in tl] + [f"{n}{s}.gov", f"{n}-{s}.gov", f"{n}{s}.org", f"{n}{s}.com", f"{pre}{n}{s}.org",
                f"{pre}{n}{s}.com", f"{pre}{n}{s}.gov", f"{n}.{s}.us", f"ci.{n}.{s}.us", f"{k}.{n}.{s}.us", f"{n}{k}.org",
                f"{n}{k}.com", f"{n}{k}{s}.org", f"{n}.org", f"{n}.gov", f"{n}{k}.gov"]
    return list(dict.fromkeys(out))


def resolves(host):
    try:
        socket.getaddrinfo(host, 443)
        return True
    except Exception:
        return False


def fetch(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html", "Accept-Language": "en-US"})
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.geturl(), r.read(400_000).decode("utf-8", "replace")
    except Exception:
        return None, ""


def check(url, name, kind, st, county, need_county):
    final, body = fetch(url)
    if not final or len(body) < 1500:
        return None
    t = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    title = html.unescape(re.sub(r"\s+", " ", t.group(1))).strip()[:160] if t else ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", body)))
    text = re.sub(r"\s+", " ", text)
    if PARKED.search(title) or PARKED.search(text[:3000]) and len(text) < 8000:
        return None
    w = words(name)
    nm = r"\b" + r"\W+".join(map(re.escape, w)) + r"\b"
    if not re.search(nm, title, re.I) and not re.search(nm, text[:6000], re.I):
        return None
    k = kind.lower().replace("charter ", "")
    kind_hit = re.search(nm + r"\W+" + k + r"\b|\b" + k + r"\W+of\W+" + nm, title + " " + text[:20000], re.I)
    if not kind_hit and k not in ("city",):
        return None
    if not (re.search(r"\b" + STATES[st] + r"\b", text, re.I) or re.search(r",?\s" + st + r"\s+\d{5}\b", text)):
        return None
    if need_county and county and not (re.search(r"\b" + re.escape(county) + r"\s+(County|Parish)\b", title + " " + text[:20000], re.I)
                                       or re.sub(r"[^a-z]", "", county.lower()) in re.sub(r"[^a-z]", "", final.lower().split("/")[2])):
        return None                     # a same-named place elsewhere in the state: the page has to name this one's county
    if re.search(r"(?i)\b(realtor|real estate|hotel|apartments|chamber of commerce|wikipedia|zillow|church|process servers?|"
                 r"attorneys?|law firm|insurance|domain|news)\b", title):
        return None
    if any(a != st and (re.search(r"\b" + nm + r"\b", title) or re.search(r"[,(]\s*" + a + r"\b", title)) for a, nm in STATES.items()):
        return None
    return final, title


def main():
    data, pcsv, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    minpop = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
    threads = int(sys.argv[5]) if len(sys.argv) > 5 else 48
    pop = {}
    for r in csv.DictReader(open(pcsv, encoding="latin-1")):
        if r["SUMLEV"] in ("162", "170"):
            pop["p" + r["STATE"] + r["PLACE"]] = int(r["POPESTIMATE2024"])
        elif r["SUMLEV"] == "061":
            pop["m" + r["STATE"] + r["COUNTY"] + r["COUSUB"]] = int(r["POPESTIMATE2024"])
        elif r["SUMLEV"] == "050":
            pop["c" + r["STATE"] + r["COUNTY"]] = int(r["POPESTIMATE2024"])
    done = set()
    if os.path.exists(outp):
        done = {json.loads(l)["k"] for l in open(outp)}
    recs, counties, samename = [], {}, {}
    for f in sorted(os.listdir(os.path.join(data, "seat"))):
        if len(f) != 7 or not f.endswith(".json"):
            continue
        st = f[:2]
        b = json.load(open(os.path.join(data, "seat", f)))["b"]
        for i, r in b.items():
            if i[0] == "c":
                counties[i[1:6]] = re.sub(r"\s+(County|Parish|Borough|Census Area|Municipality)$", "", r[1])
            if i[0] in "pmc":
                key = (st, "".join(words(r[1])), r[0])
                samename[key] = samename.get(key, 0) + 1
        for i, r in b.items():
            if i[0] in "pmc" and not (len(r) > 2 and r[2]) and pop.get(i, 0) >= minpop and f"{st}:{i}" not in done:
                recs.append((pop[i], st, i, r[0], r[1]))
    recs.sort(reverse=True)
    print(len(recs), "without a site", flush=True)
    lock, t0 = threading.Lock(), time.time()

    def one(x):
        p, st, i, kind, name = x
        county = counties.get(i[1:6], "")
        need = samename.get((st, "".join(words(name)), kind), 0) > 1
        for host in guesses(name, kind, st):
            if not resolves(host):
                continue
            for u in (f"https://{host}/", f"https://www.{host}/", f"http://{host}/"):
                got = check(u, name, kind, st, county, need)
                if got:
                    return {"k": f"{st}:{i}", "site": got[0], "title": got[1], "pop": p}
        return {"k": f"{st}:{i}", "site": "", "pop": p}

    from concurrent.futures import wait, FIRST_COMPLETED
    n = found = 0
    ex = ThreadPoolExecutor(threads)
    pending = {ex.submit(one, x) for x in recs}
    with open(outp, "a") as fo:
        while pending:
            done, pending = wait(pending, timeout=600, return_when=FIRST_COMPLETED)
            if not done:
                print("stalled on", len(pending), flush=True)
                break
            for fu in done:
                res = fu.result()
                n += 1
                found += bool(res["site"])
                fo.write(json.dumps(res) + "\n")
            fo.flush()
            if n % 200 < len(done):
                print(n, found, round(time.time() - t0), flush=True)
    print("done", n, found, flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
