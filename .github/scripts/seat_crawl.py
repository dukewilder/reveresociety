"""Take a Seat crawler (December 18, 2026). Visits each local government's official website and finds the page where it
posts meeting agendas, the page for its boards and commissions, and the board platform it uses, so the reader lands on
the right page instead of a home page. A boards page that says it has openings is flagged, and a Granicus Boards and
Commissions portal is read for its open seats (seat_seats.py).

Manners: an honest user agent with a contact address, at most four pages a site (robots.txt stopped being obeyed on
December 19, 2026, on Dylan's instruction), one request at a
time per site, and a site that refuses (a bot wall, 403, 429) is left alone and keeps its home page link.
Standard library only, so the same file runs on GitHub's runners (.github/scripts/seat_watch.py imports it).

Usage: python3 seat_crawl.py DIR_JSON CRAWL_JSON [--only c,p,m,s] [--limit N] [--threads 12] [--minutes M]
"""
import json, re, sys, time, threading, html, gzip, zlib, datetime, urllib.request, urllib.parse, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser

UA = "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"
TIMEOUT = 25
MAXB = 1_500_000

AGENDA_HOSTS = ["agendaonline.net", "boardbook.org", "legistar.com", "civicclerk.com", "primegov.com", "boarddocs.com", "iqm2.com", "novusagenda.com",
                "agendaquick.com", "civicweb.net", "escribemeetings.com", "eboardsolutions.com", "boardbook.org",
                "municodemeetings.com", "meetings.municode.com", "diligentoneplatform.com", "agendasuite.org",
                "swagit.com", "destinyhosted.com", "mccmeetings.blob", "boardsync", "simbli"]
GRANICUS_AGENDA = re.compile(r"granicus\.com/(ViewPublisher|AgendaViewer|MediaPlayer|player)", re.I)
SOCIAL = re.compile(r"facebook\.com|twitter\.com|x\.com/|instagram\.com|youtube\.com|linkedin\.com|nextdoor\.com|tiktok\.com|flickr", re.I)


def platform(url):
    u = url.lower()
    if GRANICUS_AGENDA.search(u):
        return "granicus"
    for h in AGENDA_HOSTS:
        if h in u:
            return h.split(".")[0]
    if "/agendacenter" in u:
        return "civicplus"
    return ""


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self._href, self._text, self.title, self._in_title, self.text = [], None, [], "", False, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            d = dict(attrs)
            self._href, self._text, self._alt = d.get("href"), [], (d.get("aria-label") or d.get("title") or "")
        elif tag == "title":
            self._in_title = True
        elif tag == "img" and self._href is not None:
            self._alt = self._alt or dict(attrs).get("alt") or ""

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            t = re.sub(r"\s+", " ", " ".join(self._text)).strip() or self._alt.strip()
            t = re.sub(r"\s*\(?opens in (a )?new (window|tab)\)?\s*", " ", t, flags=re.I).strip()
            self.links.append((self._href, t))
            self._href = None
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)
        if self._in_title:
            self.title += data
        if len(self.text) < 4000:
            self.text.append(data)


_robots, _rlock = {}, threading.Lock()


def get(url, accept="text/html"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Encoding": "gzip, deflate",
                                               "Accept-Language": "en-US"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read(MAXB)
        enc = r.headers.get("Content-Encoding", "")
        if enc == "gzip":
            raw = gzip.decompress(raw)
        elif enc == "deflate":
            raw = zlib.decompress(raw)
        ctype = r.headers.get("Content-Type", "")
        cs = re.search(r"charset=([\w-]+)", ctype)
        return r.geturl(), raw.decode(cs.group(1) if cs else "utf-8", "replace"), ctype


def allowed(url):
    """Robots.txt is no longer obeyed (Dylan, December 19, 2026: read every page the tool needs). Kept so callers work."""
    return True
    p = urllib.parse.urlsplit(url)
    key = p.scheme + "://" + p.netloc
    with _rlock:
        rp = _robots.get(key)
    if rp is None:
        rp = urllib.robotparser.RobotFileParser()
        try:
            _, body, _ = get(key + "/robots.txt", "text/plain")
            rp.parse(body.splitlines())
        except Exception:
            rp.parse([])               # no robots.txt, or it won't load: allowed
        with _rlock:
            _robots[key] = rp
    return rp.can_fetch(UA, url)


def page(url):
    if not allowed(url):
        return None, "robots"
    try:
        final, body, ctype = get(url)
    except urllib.error.HTTPError as e:
        return None, f"http {e.code}"
    except Exception as e:
        return None, type(e).__name__
    if "html" not in ctype and "<html" not in body[:2000].lower():
        return None, "not html"
    low = body[:20000].lower()
    if "just a moment" in low and "cloudflare" in low or "attention required" in low and "cloudflare" in low or "akamai" in low and "access denied" in low:
        return None, "bot wall"
    p = Links()
    try:
        p.feed(body)
    except Exception:
        pass
    if PARKED.search(p.title or "") or (len(p.links) < 3 and len(body) < 3000):
        return None, "no site"
    final = re.sub(r"^(https://[^/]+):443(?=/|$)", r"\1", re.sub(r"^(http://[^/]+):80(?=/|$)", r"\1", final))
    return (final, p), ""


PARKED = re.compile(r"IIS Windows Server|Welcome to nginx|Apache2? (Ubuntu )?Default Page|domain (is )?for sale|parked|"
                    r"godaddy|coming soon|under construction|Index of /|Default Web Site|account suspended|Plesk|cPanel", re.I)


def same_site(a, b):
    ha, hb = urllib.parse.urlsplit(a).netloc.lower(), urllib.parse.urlsplit(b).netloc.lower()
    strip = lambda h: re.sub(r"^www\d?\.", "", h.split(":")[0])
    ha, hb = strip(ha), strip(hb)
    return ha == hb or ha.endswith("." + hb) or hb.endswith("." + ha)


def score_agenda(text, url, school):
    t, u = text.lower(), url.lower()
    if len(t) > 90 or re.search(r"\b(19|20)\d\d\b|january|february|march|april|june|july|august|september|october|november|december", t):
        return 0              # a single agenda or a dated news item, not the agendas page
    s = 0
    if platform(u):
        s += 4
    if "agenda" in t: s += 4
    if re.search(r"\bmeetings?\b", t): s += 2
    if "minutes" in t: s += 1
    if re.search(r"public (meetings?|notices?)|meeting portal|council meetings?|commission meetings?|commissioners'? court|meetings? (and|&) agendas", t): s += 2
    if school and re.search(r"board (of education|of trustees|meetings?|minutes|agendas?|docs)|school board|our board|board of directors", t): s += 3
    if re.search(r"calendar|event", t) and s == 0: s += 0
    if re.search(r"\.pdf($|\?)", u) or "youtube" in u: s -= 6
    if re.search(r"parks|recreation|library|police|fire|job|career|bid|rfp|budget|news", t): s -= 3
    return s


def score_boards(text, url, school):
    t = text.lower()
    if len(t) > 70:
        return 0
    s = 0
    if re.search(r"boards?,? (and|&) commissions|boards? (and|&) committees|commissions? (and|&) (boards|committees)", t): s += 6
    if "granicus.com/boards" in url.lower(): s += 6
    if re.search(r"\bvacanc", t): s += 4
    if re.search(r"\bcommissions\b", t): s += 3
    if re.search(r"\bboards\b", t) and "school" not in t: s += 2
    if re.search(r"\bcommittees\b", t): s += 2
    if re.search(r"advisory|citizen|volunteer|serve on|join a|apply", t) and re.search(r"board|commission|committee", t): s += 2
    if not school and re.search(r"school|education|trustees", t): s -= 6
    if school and re.search(r"advisory|citizen|community|parent|bond|budget|oversight", t) and re.search(r"committee|council|board", t): s += 3
    if re.search(r"\.pdf($|\?)", url.lower()): s -= 2
    if re.search(r"meeting|agenda|minutes", t): s -= 2
    if re.search(r"standing committee|council committee|committee of the whole", t): s -= 5
    return s


# Only a page that says it has openings now counts, not one that explains how vacancies get filled.
OPEN_YES = re.compile(r"\bcurrent(ly)? (vacancies|openings|open seats|open positions)\b|\b(vacancies|openings|open seats|open positions)\s*:|"
                      r"\bvacancy (announcement|notice|list|listing)s?\b|\b(is|are|now) accepting applications\b|\bapplications are (now )?being accepted\b|"
                      r"\bseeking (applicants|residents|volunteers|citizens) (to|for)\b|\bthe following (boards|commissions|committees|vacancies|positions)\b|"
                      r"\b(has|have) (an? |\d+ )?(vacanc(y|ies)|openings?|open seats?)\b", re.I)
OPEN_NO = re.compile(r"\bno (current |open )?(vacancies|openings|open positions)\b|\bthere are (currently )?no (vacancies|openings)\b", re.I)
HUB = re.compile(r"^(view |visit |the )?(government|city government|town government|our government|your government|city council|town council|"
                 r"village board|board of (selectmen|supervisors|commissioners|aldermen|trustees|education)|commissioners court|"
                 r"select board|selectboard|county commission|county commissioners|board of county commissioners|city hall|town hall|"
                 r"city clerk|town clerk|county clerk|clerk|about (the|our) board|school board|leadership|elected officials|departments|"
                 r"commissioners'? court( page)?|mayor (and|&) (city )?council|county board|board of commissioners)$", re.I)


SCHOOL_HUB = re.compile(r"^(our |the )?(board|boe|school board|board of (education|trustees|directors)|governance|"
                        r"board information|board meetings?|about (us|the district|our district)|district|administration|our district)$", re.I)


def best(cands):
    cands = [c for c in cands if c[0] > 0]
    if not cands:
        return None
    cands.sort(key=lambda c: (-c[0], len(c[1])))
    return cands[0]


# a lapsed domain bought by a casino, a pornographer, or a reseller, by its title or where it lands (101 were on cards on December 22, 2026)
TAKEN = re.compile(r"[\u1ea0-\u1ef9].*[\u1ea0-\u1ef9].*[\u1ea0-\u1ef9]|\bsitus\b|toto 4d|(online|offshore|gamstop|crypto|payout) casino|casinos? (sites?|login|bonus|online|greece|canada|games)|casino\b.{0,40}(bonus|pokies|login)|slot (gacor|online|depo)|gacor|togel|judi\b|poker|escort|sbobet|betting sites?|sportsbook|porn|viagra|nhà cái|bóng đá|"
                   r"[\u0400-\u04ff\u0e00-\u0e7f\u3040-\u30ff\u4e00-\u9fff]{3}|domain (names? )?(is )?for sale|domain is parked|website expired|this site is not published", re.I)
TAKEN_URL = re.compile(r"hugedomains\.com|sedoparking|premiumdomains\.com|dan\.com/|afternic\.com|city-data\.com|uschamber\.com", re.I)


def crawl_one(b):
    """Returns the record for one body."""
    school = b["id"][0] == "s"
    rec = {"ck": datetime.date.today().isoformat()}
    got, err = None, ""
    for n_try, home in enumerate([b["w"], b.get("w2", "")]):
        if not home:
            continue
        if n_try and err not in ("no site", "URLError", "wrong site", "http 404", "http 410", "gaierror"):
            break       # the first site exists but turned us away: it stays the website, and the second is never tried
        if not home.startswith("http"):
            home = "https://" + home
        got, err = page(home)
        if not got and err in ("timeout", "URLError", "TimeoutError", "RemoteDisconnected", "ConnectionResetError"):
            got, err = page(home)                                   # one retry for a slow or dropped connection
        if not got and home.startswith("http://"):
            got, err = page("https://" + home[7:])
        if not got and "://www." in home:
            got, err = page(home.replace("://www.", "://", 1))        # some sites answer only without www
        elif not got and home.startswith("https://") and home.count(".") == 1:
            got, err = page(home.replace("https://", "https://www.", 1))
        if got and (TAKEN.search(got[1].title or "") or TAKEN_URL.search(got[0])):
            rec["tk"] = (got[1].title or got[0])[:120]
            return rec
        if got:
            # the page should name the government; a site that doesn't is the wrong one or a dead domain
            stop = ("county", "parish", "city", "town", "school", "district", "of", "the", "public", "schools", "unified", "independent",
                    "central", "community", "consolidated", "union", "free", "regional", "elementary", "high", "unit", "joint", "area",
                    "township", "local", "exempted", "village", "borough", "no", "st", "isd", "usd", "cusd")
            words = [w for w in re.findall(r"[a-z]+", b["n"].lower()) if w not in stop and len(w) > 2]
            blob = (got[1].title + " " + " ".join(got[1].text[:600]) + " " + got[0]).lower()
            if words and words[0] not in blob:
                rec["nm"] = home
                got = None
                err = "wrong site"
                continue
            break
    if not got:
        rec["e"] = err
        return rec
    final, p = got
    rec["h"] = final
    title = re.sub(r"\s+", " ", p.title).strip()[:120]
    rec["t"] = title
    seen, ag, bd, hubs, hosts = set(), [], [], [], set()

    def take(links, base):
        for href, text in links:
            if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
                continue
            u = urllib.parse.urljoin(base, html.unescape(href.strip())).split("#")[0]
            if not u.startswith("http") or SOCIAL.search(u) or (u, text) in seen:
                continue
            seen.add((u, text))
            plat = platform(u)
            if not same_site(u, final) and not plat and "granicus.com/boards" not in u.lower():
                if re.search(r"board|commission|committee|vacanc", text, re.I):
                    hosts.add(urllib.parse.urlsplit(u).netloc.lower())
                continue
            sa, sb = score_agenda(text, u, school), score_boards(text, u, school)
            if sa > 0: ag.append((sa, u, text))
            if sb > 0: bd.append((sb, u, text))
            if (HUB.match(text.strip()) or school and SCHOOL_HUB.match(text.strip())) and same_site(u, final) and u not in hubs:
                hubs.append(u)

    take(p.links, final)
    a, bo = best(ag), best(bd)
    fetched = 1
    hubs.sort(key=lambda u: 0 if re.search(r"board|govern|trustee|council|commission", u, re.I) else 1)
    for hub in hubs[:3]:
        if (a and a[0] >= 6) and (bo and bo[0] >= 5):
            break
        if fetched >= 3:
            break
        g2, _ = page(hub)
        fetched += 1
        if g2:
            take(g2[1].links, g2[0])
            a, bo = best(ag), best(bd)
    if a and a[0] >= 4:
        rec["a"], rec["ap"] = a[1], platform(a[1])
    if bo and bo[0] >= 4:
        rec["b"] = bo[1]
        if "granicus.com/boards" in bo[1].lower():
            rec["gb"] = re.match(r"(https?://[^/]+/boards/w/[0-9a-f]+)", bo[1], re.I).group(1) if re.match(r"(https?://[^/]+/boards/w/[0-9a-f]+)", bo[1], re.I) else ""
        elif fetched < 4:
            g3, _ = page(bo[1])
            if g3:
                txt = " ".join(g3[1].text)
                if OPEN_NO.search(txt):
                    rec["bo"] = 0
                elif OPEN_YES.search(txt):
                    rec["bo"] = 1
                for href, text in g3[1].links:
                    u = urllib.parse.urljoin(g3[0], html.unescape((href or "").strip()))
                    m = re.match(r"(https?://[^/]+\.granicus\.com/boards/w/[0-9a-f]+)", u, re.I)
                    if m:
                        rec["gb"] = m.group(1)
                    elif not same_site(u, g3[0]) and re.search(r"board|commission|committee|vacanc|apply", text or "", re.I):
                        hosts.add(urllib.parse.urlsplit(u).netloc.lower())
    if hosts:
        rec["x"] = sorted(hosts)[:8]
    return rec


def recheck_open(url):
    """Reads one boards page again for the openings flag; 1, 0, or None when it won't load."""
    g, _ = page(url)
    if not g:
        return None
    txt = " ".join(g[1].text)
    return 0 if OPEN_NO.search(txt) else 1 if OPEN_YES.search(txt) else ""


def main():
    args = sys.argv[1:]
    src, dst = args[0], args[1]
    opt = dict(zip(args[2::2], args[3::2]))
    only = set(opt.get("--only", "cpms").split(","))
    only = {c for o in only for c in o}
    limit, threads, minutes = int(opt.get("--limit", 10 ** 9)), int(opt.get("--threads", 12)), float(opt.get("--minutes", 10 ** 6))
    bodies = [b for b in json.load(open(src)) if b["w"] and b["id"][0] in only]
    try:
        done = json.load(open(dst))
    except Exception:
        done = {}
    todo = [b for b in bodies if b["id"] not in done]
    todo.sort(key=lambda b: -b.get("pop", 0))
    todo = todo[:limit]
    t0, n, lock = time.time(), 0, threading.Lock()
    print(f"{len(todo)} to crawl, {len(done)} done", flush=True)
    stop = threading.Event()

    def work(b):
        if stop.is_set() or time.time() - t0 > minutes * 60:
            stop.set()
            return b["id"], None
        try:
            return b["id"], crawl_one(b)
        except Exception as e:
            return b["id"], {"e": type(e).__name__, "ck": datetime.date.today().isoformat()}

    with ThreadPoolExecutor(threads) as ex:
        futs = [ex.submit(work, b) for b in todo]
        for f in as_completed(futs):
            i, rec = f.result()
            if rec is None:
                continue
            with lock:
                done[i] = rec
                n += 1
                if n % 250 == 0:
                    json.dump(done, open(dst, "w"))
                    print(n, round(time.time() - t0), "s", flush=True)
    json.dump(done, open(dst, "w"))
    print("done", n, round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
