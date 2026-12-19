"""Take a Seat: the stated schedule and the members, read from each government's own site (December 19, 2026).

Most councils and boards say when they meet in a sentence on their own pages ("The City Council meets the first and
third Tuesday of each month at 7 p.m."), and list their members on a page of their own. This pass finds those pages
through the site's sitemap (robots.txt, /sitemap.xml and the like), or its home page's links when there is no sitemap,
reads the few pages most likely to hold them, and writes one line per government:

  {"k": "ST:id", "rule": [body, kind, weekday, [nth], 0, time, place, []] or null, "src": page, "mb": page, "pp": [[name, title]]}

The rule goes into data/seat/legistar.json "s", which the nightly job projects into dates every day.
Run: python3 seat_sched.py <data dir> <out.jsonl> [threads]   (it resumes where it stopped)
"""
import gzip, html, json, os, re, sys, threading, time, urllib.parse, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_crawl as C
import seat_people as P

BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
MAXB = 900_000
ORD = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "last": -1, "fifth": 5, "5th": 5}
DAYS = {d: i for i, d in enumerate(["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"])}
O = r"(first|second|third|fourth|last|1st|2nd|3rd|4th)"
D = r"(monday|tuesday|wednesday|thursday|friday|saturday)s?"
TIME = r"(\d{1,2}(?::\d{2})?\s*(?:[ap]\.?\s*m\b\.?|o'clock))"
SEP = r"\s*(?:,\s*and|,|and|&|/)\s*"
MONTHLY = re.compile(r"(?P<o1>first|second|third|fourth|last|1st|2nd|3rd|4th)(?:" + SEP + r"(?P<o2>first|second|third|fourth|last|1st|2nd|3rd|4th))?"
                     r"(?:" + SEP + r"(?P<o3>first|second|third|fourth|last|1st|2nd|3rd|4th))?\s+(?P<d>monday|tuesday|wednesday|thursday|friday|saturday)s?"
                     r"(?:\s*\((?P<pt>[^)]{0,25})\))?(?:\s+and\s+(?:monday|tuesday|wednesday|thursday|friday)s?(?:\s*\([^)]{0,25}\))?)?"
                     r"(?:\s+(?:evening|morning|night|afternoon)s?)?\s*(?:,\s*)?(?:of\s+)?(?:each|every|the|every other)?\s*(?:calendar\s+)?month"
                     r"(?:[^.;]{0,60}?\b(?P<t>" + TIME[1:-1] + r"))?", re.I)
WEEKLY = re.compile(r"(?:meets?|meetings? (?:are|is) held|convenes?)\s+(?:on\s+)?every\s+" + D + r"(?:\s+(?:evening|morning|night|afternoon)s?)?"
                    r"(?:[^.;]{0,60}?\b" + TIME + r")?", re.I)
SUBJ = re.compile(r"((?:the )?(?:[A-Z][\w&'.-]*\s+){0,5}(?:Council|Commission|Board(?: of [A-Z]\w+)?|Committee|Trustees|Selectboard|"
                  r"Commissioners|Court|Aldermen|Supervisors|Assembly|Legislature|Selectmen))\s*(?:,[^,]{0,40},\s*)?"
                  r"(?:holds|meets|will meet|regularly meets|conducts|shall meet|generally meets|typically meets|normally meets|usually meets)", re.S)
GOVSUBJ = re.compile(r"(city|town|village|borough|township|common|county|parish)\s+(council|commission|board)|board of (trustees|supervisors|"
                     r"commissioners|aldermen|selectmen|education|directors|school)|selectboard|select board|commissioners court|"
                     r"school board|county court|council$|legislature|fiscal court|police jury|board of chosen", re.I)
NOTGOV = re.compile(r"planning|zoning|park|library|historic|housing|ethics|appeal|adjustment|youth|arts|tree|beautif|cemetery|airport|"
                    r"utilit|water|sewer|cable|museum|senior|economic|development|tourism|recreation|personnel|civil service|pension|"
                    r"advisory|committee|task force|foundation|chamber|club|association|church|pta|booster", re.I)

SCHED_URL = re.compile(r"(city|town|village|borough|township|common)[-_]?council|council|village[-_]?board|board[-_]?of[-_]?(trustees|supervisors|"
                       r"commissioners|aldermen|education|selectmen|directors)|select[-_]?board|selectmen|commissioners|county[-_]?commission|"
                       r"school[-_]?board|board[-_]?meetings?|public[-_]?meetings?|meetings|agendas?|governing|government|aldermen|trustees", re.I)
MEMB_URL = re.compile(r"council[-_]?members?|councilmembers|mayor[-_]?(and|&)[-_]?(city[-_]?)?council|mayor[-_]?council|elected[-_]?officials|"
                      r"board[-_]?members|meet[-_]?the[-_]?(council|board|commission)|trustees|commissioners|aldermen|selectmen|selectboard|"
                      r"board[-_]?of[-_]?(education|trustees|supervisors|commissioners|directors)|school[-_]?board|city[-_]?council|town[-_]?council|"
                      r"village[-_]?board|governing[-_]?body|legislators", re.I)
SKIP_URL = re.compile(r"\.(pdf|docx?|xlsx?|jpe?g|png|gif|mp4|mp3|zip)(\?|$)|/news|/blog|/press|/archive|/minutes?/|/20\d\d/|"
                      r"[?&](eid|catid|cid|id)=|/calendar/|/event|/job|/bid|/rfp|/staff-directory|/departments?/(?!.*council)|"
                      r"/tag/|/category/|/author/|/feed|/wp-content|/search", re.I)


def get(url, browser=False):
    h = {"User-Agent": BROWSER if browser else C.UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
         "Accept-Encoding": "gzip, deflate", "Accept-Language": "en-US,en;q=0.9"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=15) as r:
        raw = r.read(MAXB)
        enc = r.headers.get("Content-Encoding", "")
        raw = gzip.decompress(raw) if enc == "gzip" else zlib.decompress(raw) if enc == "deflate" else raw
        cs = re.search(r"charset=([\w-]+)", r.headers.get("Content-Type", ""))
        try:
            return r.geturl(), raw.decode(cs.group(1) if cs else "utf-8", "replace")
        except LookupError:
            return r.geturl(), raw.decode("utf-8", "replace")


def fetch(url):
    """The page, as RevereSocietyBot first and as a browser when the site turns the bot away."""
    for browser in (False, True):
        try:
            final, body = get(url, browser)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 406, 429, 503) and not browser:
                continue
            return None, ""
        except Exception:
            return None, ""
        low = body[:20000].lower()
        if not browser and ("just a moment" in low or "attention required" in low or "access denied" in low or "captcha" in low):
            continue
        return final, body
    return None, ""


def text_of(body):
    body = re.sub(r"(?is)<(script|style|noscript|svg|nav|header|footer)[^>]*>.*?</\1>", " ", body)
    body = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d|td|tr|section)>", "\n", body)
    return re.sub(r"[ \t\r\f\v]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))


def sitemap_urls(root):
    urls, todo, seen = [], [], set()
    final, rob = fetch(root + "/robots.txt")
    if final:
        todo += re.findall(r"(?im)^\s*sitemap:\s*(\S+)", rob)
    todo += [root + "/sitemap.xml", root + "/sitemap_index.xml", root + "/wp-sitemap.xml", root + "/sitemap"]
    n = 0
    while todo and n < 8 and len(urls) < 20000:
        sm = todo.pop(0)
        if sm in seen:
            continue
        seen.add(sm); n += 1
        final, body = fetch(sm)
        if not final or "<loc" not in body[:50000]:
            continue
        locs = [html.unescape(x.strip()) for x in re.findall(r"<loc>\s*(.*?)\s*</loc>", body, re.S)]
        subs = [x for x in locs if re.search(r"sitemap|\.xml(\.gz)?$", x, re.I)]
        pages = [x for x in locs if x not in subs]
        urls += pages
        subs.sort(key=lambda x: (0 if re.search(r"page|content|post_type-page|pages", x, re.I) else 1, len(x)))
        todo = subs[:6] + todo
        if pages and len(urls) > 300 and not todo:
            break
    return urls


def home_links(home):
    g, _ = C.page(home)
    if not g:
        final, body = fetch(home)
        if not final:
            return []
        p = C.Links()
        try:
            p.feed(body)
        except Exception:
            pass
        g = (final, p)
    out = []
    for href, t in g[1].links:
        u = urllib.parse.urljoin(g[0], html.unescape((href or "").strip()))
        if u.startswith("http") and C.same_site(u, g[0]):
            out.append((u.split("#")[0], (t or "").strip()))
    return out


def rank(urls, rx, root):
    sc = []
    for u, t in urls:
        if SKIP_URL.search(u) or not C.same_site(u, root):
            continue
        path = urllib.parse.urlsplit(u).path
        hit = rx.search(path) or rx.search(t.replace(" ", "-"))
        if not hit:
            continue
        s = 10 - min(path.count("/"), 6) - len(path) / 60
        if re.search(r"(city|town|village|county|borough|township)[-_]?(council|commission|board)|board[-_]of|selectboard|school[-_]board",
                     path + " " + t, re.I):
            s += 6
        sc.append((s, u))
    out, seen = [], set()
    for s, u in sorted(sc, reverse=True):
        key = u.rstrip("/").lower()
        if key not in seen:
            seen.add(key); out.append(u)
    return out


VEND = re.compile(r"https?://(?:go\.)?boarddocs\.com/[a-z]{2,3}/[\w-]+/Board\.nsf|https?://meetings\.boardbook\.org/Public/Organization/\d+|"
                  r"https?://simbli\.eboardsolutions\.com/[^\"'\s<>]+|https?://[\w-]+\.(?:civicweb\.net|diligentoneplatform\.com)|"
                  r"https?://[\w-]+\.legistar\.com|https?://[\w-]+\.primegov\.com|https?://[\w-]+\.(?:portal\.)?civicclerk\.com|"
                  r"https?://[\w-]+\.granicus\.com/ViewPublisher\.php\?view_id=\d+|https?://[\w-]+\.novusagenda\.com|"
                  r"https?://[\w-]+\.iqm2\.com|https?://[\w.-]+\.escribemeetings\.com", re.I)


def schedule(text, fallback):
    best = None
    for rx, kind in ((MONTHLY, "monthly"), (WEEKLY, "weekly")):
        for m in rx.finditer(text):
            g = m.groups()
            if kind == "monthly":
                gd = m.groupdict()
                ns = sorted({ORD[gd[x].lower()] for x in ("o1", "o2", "o3") if gd[x]}, key=lambda n: 9 if n == -1 else n)
                pt = re.search(TIME, gd["pt"] or "", re.I)
                wd, tm = DAYS[gd["d"].lower()], gd["t"] or (pt.group(1) if pt else "")
            else:
                ns, wd, tm = [], DAYS[g[0].lower()], g[1] or ""
            lead = text[max(0, m.start() - 220): m.start() + 10]
            subj = None
            for s in SUBJ.finditer(lead):
                subj = s
            name = re.sub(r"^the\s+", "", subj.group(1).strip(), flags=re.I) if subj else ""
            name = re.split(r"\s+The\s+", name)[-1]
            if len(name.split()) > 6:
                name = " ".join(name.split()[-4:])
            score = (3 if name and GOVSUBJ.search(name) else 1 if not name else 0) - (3 if NOTGOV.search(name + " " + lead[-90:]) else 0)
            if score <= 0:
                continue
            t = re.sub(r"\s+", "", tm.lower()).replace(".", "")
            mt = re.match(r"(\d{1,2})(?::(\d\d))?(am|pm|o'clock)", t)
            hh = ""
            if mt:
                h, mi, ap = int(mt.group(1)), mt.group(2) or "00", mt.group(3)
                if ap == "o'clock":
                    ap = "pm" if 1 <= h <= 9 else "am"
                if 1 <= h <= 12:
                    hh = f"{h}:{mi} {ap.upper()}"
            rule = [name or fallback, kind, wd, ns, 0, hh, "", []]
            if not best or score > best[0]:
                best = (score, rule)
    return best[1] if best else None


def one(item):
    try:
        return _one(item)
    except Exception as e:
        return {"k": item[0], "rule": None, "src": "", "mb": "", "pp": [], "err": type(e).__name__}


def _one(item):
    k, kind, site, school = item[:4]
    final, _ = fetch(site)
    if final:
        site = final
    root = re.match(r"https?://[^/]+", site).group(0)
    fallback = "Board" if school else {"City": "City council", "Town": "Town council", "Village": "Village board",
                                       "Borough": "Borough council", "Township": "Township board", "County": "County commission",
                                       "Parish": "Parish council"}.get(kind, "Council")
    urls = [(u, "") for u in sitemap_urls(root)]
    hl = home_links(site)
    urls += hl
    out = {"k": k, "rule": None, "src": "", "mb": "", "pp": [], "n": len(urls)}
    cands = rank(urls, SCHED_URL, root)[:5]
    pages = {}
    for u in [site] + cands:
        final, body = fetch(u)
        if not final:
            continue
        pages[u] = body
        if not out.get("vend"):
            v = VEND.search(body)
            if v:
                out["vend"] = v.group(0)
        r = schedule(text_of(body), fallback)
        if r and (not out["rule"] or (GOVSUBJ.search(r[0]) and not GOVSUBJ.search(out["rule"][0]))):
            out["rule"], out["src"] = r, final
            if GOVSUBJ.search(r[0]):
                break
    if item[4]:                                     # people wanted
        for u in rank(urls, MEMB_URL, root)[:4]:
            try:
                pp = P.people(u)
            except Exception:
                pp = []
            if pp:
                out["mb"], out["pp"] = u, pp
                break
    return out


def main():
    data, outp = sys.argv[1], sys.argv[2]
    threads = int(sys.argv[3]) if len(sys.argv) > 3 else 32
    shard = [int(x) for x in sys.argv[4].split("/")] if len(sys.argv) > 4 else [0, 1]     # "i/n": this machine's share
    import zlib as _z
    import datetime
    today = datetime.date.today().isoformat()
    done = set()
    if os.path.exists(outp):
        for l in open(outp):
            try:
                done.add(json.loads(l)["k"])
            except Exception:
                pass
    items = []
    for f in sorted(os.listdir(os.path.join(data, "seat"))):
        if len(f) != 7 or not f.endswith(".json"):
            continue
        st = f[:2]
        for i, r in json.load(open(os.path.join(data, "seat", f)))["b"].items():
            r = (r + [""] * 15)[:15]
            k = f"{st}:{i}"
            if k in done or not r[2].startswith("http") or r[9] or _z.crc32(k.encode()) % shard[1] != shard[0]:
                continue
            has_mt = any(m[0] >= today for m in (r[10] or []))
            if has_mt and r[14]:
                continue
            items.append((k, r[0], r[2], i[0] == "s", not r[14]))
    print(len(items), "to read", flush=True)
    from concurrent.futures import wait, FIRST_COMPLETED
    t0, n = time.time(), 0
    ex = ThreadPoolExecutor(threads)
    pending = {ex.submit(one, it) for it in items}
    with open(outp, "a") as fo:
        while pending:                  # results as they come; a site that hangs a thread for ten minutes is left behind
            done, pending = wait(pending, timeout=600, return_when=FIRST_COMPLETED)
            if not done:
                print("stalled on", len(pending), flush=True)
                break
            for fu in done:
                n += 1
                fo.write(json.dumps(fu.result()) + "\n")
            fo.flush()
            if n % 250 < len(done):
                print(n, round(time.time() - t0), flush=True)
    print("done", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
