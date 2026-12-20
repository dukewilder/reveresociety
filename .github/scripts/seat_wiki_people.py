"""Take a Seat: who sits on the governing body, from the body's Wikipedia article (December 20, 2026).

Most of the largest counties and cities refuse automated readers at their own sites, and their member pages are built
in too many ways for one reader. Their councils and boards each have a Wikipedia article that keeps a table of the
current members, kept current by its editors within days of a swearing-in. This finds that article by the usual titles
("Bexar County Commissioners Court", "Los Angeles City Council", "Cobb County Board of Commissioners"), reads the
members table, and writes the roster onto the card where the card has none, with the article as its source. Each
month it reads the articles again, so a roster from this file changes when the article does.

Run: python3 seat_wiki_people.py read <data dir> <out.jsonl> [min population]      then
     python3 seat_wiki_people.py apply <data dir> <in.jsonl>
"""
import html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

UA = "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"
API = "https://en.wikipedia.org/w/api.php?"
STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut",
          "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
          "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
          "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
          "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
          "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
          "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
          "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
COUNTY_BODIES = ["Board of Supervisors", "Board of Commissioners", "Board of County Commissioners", "Commissioners Court",
                 "Council", "Commission", "Legislature", "Board of Legislators", "Board", "Fiscal Court", "Commissioners",
                 "County Council", "Board of Chosen Freeholders"]
CITY_BODIES = ["City Council", "Common Council", "Board of Aldermen", "City Commission", "Council", "Metropolitan Council",
               "Metro Council", "Board of Supervisors", "Town Council", "Village Board"]
SECTION = re.compile(r"^=+\s*(current\s+)?(members(hip)?|composition|commissioners|supervisors|council ?members|legislators|"
                     r"aldermen|alderpersons|current council|current board|current court|current commission|"
                     r"current legislature|current members and districts|districts|current officeholders)\b", re.I)
NOTNAME = re.compile(r"\b(vacant|tbd|tba|district|ward|precinct|seat|position|democrat(ic)?|republican|independent|nonpartisan|party|"
                     r"at[- ]large|chair|mayor|judge|president|county|city|elected|term|since|incumbent|socialists?|aligned|"
                     r"members?|council|board|commission(er)?s?|supervisors?|areas?|represented|unincorporated|cities|towns|population|"
                     r"total|seats?)\b|^\d", re.I)


def api(params):
    """One API call, a second apart, waiting out a 429 as Wikipedia asks (maxlag and Retry-After)."""
    params = dict(params, format="json", formatversion="2", maxlag="5")
    req = urllib.request.Request(API + urllib.parse.urlencode(params), headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    for n in range(6):
        time.sleep(1)
        try:
            return json.load(urllib.request.urlopen(req, timeout=40))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * (n + 1))
    raise RuntimeError("Wikipedia kept asking us to wait")


def existing(titles):
    """The titles that exist, after redirects: {asked: final}."""
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        try:
            q = api({"action": "query", "titles": "|".join(chunk), "redirects": 1})["query"]
        except Exception:
            continue
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        red = {r["from"]: r["to"] for r in q.get("redirects", [])}
        ok = {p["title"] for p in q.get("pages", []) if not p.get("missing") and not p.get("invalid")}
        for t in chunk:
            f = norm.get(t, t)
            f = red.get(f, f)
            if f in ok:
                out[t] = f
    return out


def candidates(st, kind, name):
    s = STATES[st]
    base = re.sub(r"\s+(city|town|village|borough|municipality|consolidated government|unified government|metro government)$", "", name, flags=re.I)
    if kind == "County" or re.search(r"\b(county|parish|borough)$", name, re.I):
        bodies = COUNTY_BODIES
    else:
        bodies = CITY_BODIES
    out = []
    for b in bodies:
        t = f"{base} {b}"
        out += [f"{t} ({s})", f"{t}, {s}", t]
    return out


def clean(cell):
    c = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", cell, flags=re.S)
    c = re.sub(r"\{\{(?:efn|refn|sfn|cite|ref)[^{}]*\}\}", "", c, flags=re.I)
    m = re.search(r"\{\{\s*(?:sortname|sort name)\s*\|([^|}]+)\|([^|}]+)", c, re.I)
    if m:
        return f"{m.group(1).strip()} {m.group(2).strip()}"
    c = re.sub(r"\{\{\s*(?:vanchor|anchor|nowrap|small|center|sronly|abbr)\s*\|([^{}|]+)[^{}]*\}\}", r"\1", c, flags=re.I)
    m = re.search(r"\{\{\s*sort\s*\|[^|}]*\|([^}]+)\}\}", c, re.I)
    if m:
        c = m.group(1)
    c = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", c, flags=re.I)
    c = re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", r"\2", c)
    c = re.sub(r"\[\[([^\]]+)\]\]", r"\1", c)
    c = re.sub(r"\{\{[^{}]*\}\}", "", c)
    c = re.sub(r"(?i)<br\s*/?>", " ", c)
    c = re.sub(r"'{2,}|<[^>]+>", "", c)
    c = re.sub(r"^\s*(?:[a-z\-]+\s*=\s*(?:\"[^\"]*\"|[^\s|]+)\s*)+\|", "", c, flags=re.I)   # cell attributes
    return html.unescape(re.sub(r"\s+", " ", c)).strip(" |*")


try:
    FIRST = {l.strip() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "first_names.txt"))
             if l.strip() and not l.startswith("#")}
except OSError:
    FIRST = set()


def person(c, sortname=False):
    """A person's name: a first name on the Census Bureau's list (or a name the article marks as a person with
    {{sortname}}), not a neighborhood, a header or a committee."""
    if not c or len(c) > 45 or NOTNAME.search(c) or not re.match(r"^[A-ZÀ-Ý]", c):
        return False
    if re.search(r",(?!\s*(Jr|Sr|II|III|IV)\b)", c):
        return False                                 # "Shelby Township, Utica": a list of places
    w = c.replace(",", " ").split()
    if not (2 <= len(w) <= 5 and all(re.match(r"^[A-ZÀ-Ýa-z][\w.'’\-]*$", x) for x in w)):
        return False
    return sortname or not FIRST or w[0].lower().strip(".") in FIRST or (len(w[0]) <= 2 and w[0].endswith("."))


def tables(wt):
    """(section heading, table text) for each wikitable."""
    out, head = [], ""
    pos = 0
    for m in re.finditer(r"^(=+[^=\n]+=+)\s*$|\{\|", wt, re.M):
        if m.group(1):
            head = m.group(1)
            continue
        depth, i = 0, m.start()
        while i < len(wt):
            if wt.startswith("{|", i):
                depth += 1; i += 2
            elif wt.startswith("|}", i):
                depth -= 1; i += 2
                if depth == 0:
                    break
            else:
                i += 1
        if m.start() >= pos:
            out.append((head, wt[m.start():i]))
            pos = i
    return out


YEAR_NOW = __import__("datetime").date.today().year


def current(head, hdr, t):
    """A table of the members sitting now, not of everyone who has sat: its heading says current, or its years run
    to now (a next election or term end still ahead, or recent start years and no closed terms)."""
    if re.search(r"\bcurrent\b|\bpresent\b|\bincumbent", head, re.I):
        return True
    years = [int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", re.sub(r"\[\[(?:File|Image):[^\]]*\]\]|<ref.*?</ref>", "", t, flags=re.S))]
    if any(re.search(r"next election|term (ends|expires)|up for (re-?)?election|end of term", h, re.I) for h in hdr):
        return bool(years) and max(years) >= YEAR_NOW
    if any(re.search(r"took office|since|assumed office|first elected|term (began|start)|start|elected", h, re.I) for h in hdr):
        return bool(years) and max(years) >= YEAR_NOW - 4 and min(years) >= YEAR_NOW - 40
    return False                                     # no years at all: roster() accepts it only with one person a seat


def roster(wt):
    best = None
    for head, t in tables(wt):
        if "wikitable" not in t[:200]:
            continue
        if head and not SECTION.match(head) and not re.search(r"member|composition|current", head, re.I):
            continue
        if re.search(r"past|former|previous|history|historical|list of", head, re.I):
            continue
        rows = re.split(r"\n\|-[^\n]*", t)
        hdr = []
        for r in rows[:2]:
            hs = re.findall(r"^!\s*(.*)$", r, re.M)
            if hs:
                hdr = [clean(h.split("!!")[0]) for h in "!!".join(hs).split("!!")]
                break
        if any(re.search(r"left office|term end|end of term|served until|departed", h, re.I) for h in hdr) and \
                not re.search(r"present|incumbent", t, re.I):
            continue                                     # a table of former members
        if hdr and re.match(r"(year|term|election|session|congress)\b", hdr[0], re.I):
            continue                                     # a table of years, not of seats
        label = next((h for h in hdr if re.match(r"(district|ward|precinct|seat|position|area|zone)\b", h, re.I)), "")
        label = re.match(r"\w+", label).group(0).title() if label else ""
        found, data_rows = [], 0
        for r in rows:
            if re.search(r"^!", r, re.M) and not re.search(r"^\|", r, re.M):
                continue
            cells = []
            for line in re.findall(r"^[|!](?!\}|-)(.*)$", r, re.M):
                cells += [x for x in re.split(r"\|\||!!", line)]
            raw = cells
            cells = [clean(c) for c in cells]
            if any(re.fullmatch(r"vacant", c, re.I) for c in cells):
                continue
            joined = " ".join(cells)
            if re.search(r"\b(19|20)\d{2}\s*[–\-]\s*(19|20)?\d{2}\b", joined) and not re.search(r"present|incumbent", joined, re.I):
                continue                                 # a former member: a closed term
            if sum(1 for c in cells if c) < 2:
                continue
            data_rows += 1
            name = next((c for c, rc in zip(cells, raw) if person(c, bool(re.search(r"\{\{\s*sort ?name", rc, re.I)))), None)
            if name:
                name = name.rstrip(",.") if not re.search(r"\b(Jr|Sr)\.$", name) else name.rstrip(",")
            if not name:
                continue
            seat = ""
            for c in cells:
                if c == name:
                    break
                m = re.match(r"^(?:(district|ward|precinct|seat|position|area|zone)\s*)?(\d{1,2}[A-Za-z]?|[IVX]{1,4}|at[- ]large(?: \w+)?)(?:st|nd|rd|th)?\b",
                             c, re.I)
                if m:
                    seat = m.group(2)
                    if m.group(1):
                        label = label or m.group(1).title()
                    break
            role = next((c for c in cells if re.fullmatch(r"(vice[- ])?(chair(man|woman|person)?|president|presiding officer|mayor|"
                                                          r"county judge|county executive|county mayor|"
                                                          r"speaker|majority leader|minority leader|mayor pro tem(pore)?|"
                                                          r"president pro tem(pore)?|vice[- ]president)", c, re.I)), "")
            if seat and re.match(r"at", seat, re.I):
                title = "At-large"
            elif seat:
                title = f"{label or 'District'} {seat}"
            else:
                title = ""
            if role:
                title = f"{role.capitalize()}, {title}" if title else role.capitalize()
            if name not in [f[0] for f in found]:
                found.append([name, title or "Member"])
        if len(found) * 10 < data_rows * 8:
            continue                                     # too many rows read as no one: a partial or a muddled table
        seats = [f[1] for f in found if f[1] != "Member"]
        unique = bool(seats) and len(seats) == len(set(seats)) and len(seats) * 10 >= len(found) * 8
        if not current(head, hdr, t) and not (unique and not re.search(r"\b(19|20)\d\d\b", " ".join(hdr))):
            continue
        seated = sum(1 for f in found if f[1] != "Member")
        score = (seated * 2 >= len(found), len(found))
        if 3 <= len(found) <= 60 and (not best or score > best[0]):
            best = (score, found)
    return best[1] if best else []


def records(data, minpop):
    pop = {}
    p = os.path.join(data, "seat", "pop.json")
    if os.path.exists(p):
        pop = json.load(open(p))
    for f in sorted(os.listdir(os.path.join(data, "seat"))):
        if re.fullmatch(r"[A-Z]{2}\.json", f):
            for i, r in json.load(open(os.path.join(data, "seat", f)))["b"].items():
                if i[0] in "cp" and pop.get(i, 0) >= minpop:
                    yield f[:2], i, r


def run_read(data, out, minpop=100000):
    jobs = [(st, i, r) for st, i, r in records(data, minpop)]
    print(len(jobs), "governments", flush=True)
    asked = {}
    for st, i, r in jobs:
        asked[(st, i)] = candidates(st, r[0], r[1])
    allt = sorted({t for v in asked.values() for t in v})
    found = existing(allt)
    with open(out, "w") as fo:
        for (st, i), cands in asked.items():
            for t in cands:
                if t not in found:
                    continue
                title = found[t]
                if re.search(r"election|district|list of|history", title, re.I) or not re.search(
                        r"council|board|commission|court|legislature|supervisors|aldermen|commissioners|freeholders|selectmen", title, re.I):
                    continue
                try:
                    wt = api({"action": "parse", "page": title, "prop": "wikitext", "redirects": 1})["parse"]["wikitext"]
                except Exception:
                    continue
                if STATES[st] not in wt and st not in wt:
                    continue
                if (i[0] == "p") == bool(re.search(r"(?<!City-)\b(county|parish|borough)\b", title, re.I)):
                    continue                             # a city's card given its county's board, or the reverse
                pp = roster(wt)
                if pp:
                    fo.write(json.dumps({"k": f"{st}:{i}", "title": title, "pp": pp}, ensure_ascii=False) + "\n")
                    fo.flush()
                    break


def run_apply(data, path):
    files, n = {}, 0
    for l in open(path):
        o = json.loads(l)
        st, i = o["k"].split(":")
        if st not in files:
            files[st] = json.load(open(os.path.join(data, "seat", f"{st}.json")))
        r = files[st]["b"].get(i)
        if r is None:
            continue
        r = (r + [""] * 15)[:15]
        src = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(o["title"].replace(" ", "_"))
        if not r[14] or r[12] == src:
            r[14], r[12] = o["pp"], src
            n += 1
        while r and r[-1] in ("", None, []):
            r.pop()
        files[st]["b"][i] = r
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} rosters from Wikipedia articles")


def run_reparse(prev, out):
    """Read again the articles an earlier run found, with the current rules."""
    with open(out, "w") as fo:
        for l in open(prev):
            o = json.loads(l)
            try:
                wt = api({"action": "parse", "page": o["title"], "prop": "wikitext", "redirects": 1})["parse"]["wikitext"]
            except Exception:
                continue
            pp = roster(wt)
            if pp:
                fo.write(json.dumps({"k": o["k"], "title": o["title"], "pp": pp}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "reparse":
        run_reparse(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "read":
        run_read(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 100000)
    else:
        run_apply(sys.argv[2], sys.argv[3])
