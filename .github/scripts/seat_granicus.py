"""Take a Seat: Granicus agenda feeds (ViewPublisherRSS.php?view_id=N&mode=agendas), December 19, 2026.

meetings(url): the governing body's next posted meetings from a Granicus feed, else the days it has met on this year.
Granicus answers a home connection quickly and the cloud slowly, so the home relay reads these every night.
"""
import datetime, html, re, sys, os, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_legistar as L

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
ITEM = re.compile(r"^(?P<name>.*?)(?:\s+on\s+(?P<d2>\d{4}-\d\d-\d\d)\s+(?P<t2>\d{1,2}:\d\d\s*[AP]M))?\s+-\s+(?P<d>[A-Z][a-z]{2} \d{1,2}, \d{4})$")
GOVB = re.compile(r"city council|town council|village board|board of trustees|board of supervisors|county council|board of commissioners|"
                  r"county commission|commissioners court|common council|board of aldermen|select ?board|borough council|metro council|"
                  r"council meeting|regular (city )?council|^council\b|board of education|school board|city commission|^regular meeting", re.I)
NOT = re.compile(r"cancel|postpon|test|training|video|work ?session|workshop|special|study|closed|committee|planning|zoning|retreat|budget", re.I)


def parse(items):
    out = []
    for it in items:
        m = ITEM.match(re.sub(r"\s+", " ", html.unescape(it)).strip())
        if not m:
            continue
        try:
            d = datetime.datetime.strptime(m.group("d"), "%b %d, %Y").date()
        except ValueError:
            continue
        name = re.sub(r"\s*[-–]\s*(cancel\w*|revised|amended)$", "", m.group("name").strip(), flags=re.I)
        mo = re.search(r"\s+on\s+(\d{4}-\d\d-\d\d)\s+(\d{1,2}:\d\d\s*[AP]M)", name)
        if mo:                          # "City Council on 2026-12-21 5:00 PM - SPECIAL MEETING ..."
            tm0 = mo.group(2)
            name = name[:mo.start()].strip()
        else:
            tm0 = ""
        tm = m.group("t2") or tm0
        at = re.search(r"@\s*(\d{1,2}(?::\d\d)?\s*[ap]\.?m\.?)", name, re.I)
        if at:
            tm = tm or at.group(1)
            name = name[:at.start()].strip()
        out.append((d, name, tm, "cancel" in it.lower()))
    return out


SCHOOL = re.compile(r"school|board of education|trustees.*(isd|usd)", re.I)


def governing(rows, school=False):
    cnt = {}
    for d, n, t, c in rows:
        if GOVB.search(n) and not NOT.search(n) and bool(SCHOOL.search(n)) == school:
            cnt[n] = cnt.get(n, 0) + 1
    return max(cnt, key=cnt.get) if cnt else ""


def from_items(items, link, today=None, school=False):
    today = today or datetime.date.today()
    rows = parse(items)
    if not rows or max(r[0] for r in rows) < today - datetime.timedelta(days=150):
        return [], None
    body = governing(rows, school)
    up = sorted({(d, n, t) for d, n, t, c in rows if today <= d <= today + datetime.timedelta(days=120) and not c
                 and not re.search(r"test|training|video", n, re.I)})
    mt = [[d.isoformat(), L.tidy_time(t), n[:80], link] for d, n, t in up]
    if body:
        mine = [m for m in mt if m[2] == body]
        if mine and mine[0] not in mt[:3]:
            mt = sorted(mt[:2] + mine[:1])
    rule = None
    if body:
        hist = [(d.isoformat(), t, "City Council" if not L.GOV.search(body) else body, "") for d, n, t, c in rows
                if n == body and not c and d < today]
        rule = L.infer(hist)
        if rule:
            rule[0] = body
    return mt[:6], rule


def meetings(url, today=None, school=False):
    m = re.match(r"https?://([\w-]+)\.granicus\.com/.*view_id=(\d+)", url or "")
    if not m:
        return [], None
    rss = f"https://{m.group(1)}.granicus.com/ViewPublisherRSS.php?view_id={m.group(2)}&mode=agendas"
    try:
        b = urllib.request.urlopen(urllib.request.Request(rss, headers={"User-Agent": UA}), timeout=25).read(600000).decode("utf-8", "replace")
    except Exception:
        return [], None
    items = re.findall(r"<title>(.*?)</title>", b, re.S)[1:]
    return from_items(items, f"https://{m.group(1)}.granicus.com/ViewPublisher.php?view_id={m.group(2)}", today, school)
