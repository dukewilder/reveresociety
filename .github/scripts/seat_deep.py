"""Take a Seat, the deep pass (December 18, 2026). For each government the crawl already read, it adds:

  mt  the next meetings, up to three: [ISO date, time or "", body name, link]. From CivicClerk's public API, from a
      CivicPlus Agenda Center (each agenda's link carries its meeting date), from an IQM2 calendar feed, or, on any other
      agendas page, from the dates printed beside its agenda links. Only dates from today to 75 days out count.
  sv  open seats the government's own site lists: [board name, seats listed as vacant, link]. Read from the boards page
      and up to twelve board pages it links, counting roster lines that say a seat is vacant ("Vacant", "Seat 3: Vacant",
      "2 vacancies"), never vacant lots, vacancy rates, or vacancy taxes.
  mb  the page that lists who sits on the body: council members, commissioners, trustees, the board of education.

Same manners as seat_crawl.py: honest user agent, one site at a time per thread, a refusal ends it.

Usage: python3 seat_deep.py DIR_JSON CRAWL_JSON DEEP_JSON [--min-pop N] [--kinds cpms] [--threads 16] [--minutes M]
"""
import json, re, sys, os, time, html, datetime, threading, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_crawl as C

MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
DATE_RES = [
    re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d\d)\b", re.I),
    re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](20\d\d)\b"),
    re.compile(r"\b(20\d\d)-(\d{2})-(\d{2})\b"),
    re.compile(r"_(\d{2})(\d{2})(20\d\d)-\d+"),                    # CivicPlus Agenda Center file names
]
TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?\b", re.I)
NOT_MEETING = re.compile(r"minutes|packet only|cancel|postponed|notice of (meeting )?cancellation|video|audio|budget book|"
                         r"annual report|ordinance|resolution no|election results", re.I)


def find_dates(s):
    out = []
    for k, rx in enumerate(DATE_RES):
        for m in rx.finditer(s):
            try:
                if k == 0:
                    d = datetime.date(int(m.group(3)), MONTHS[m.group(1)[:3].lower()], int(m.group(2)))
                elif k == 1 or k == 3:
                    d = datetime.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
                else:
                    d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                out.append(d)
            except Exception:
                pass
    return out


def find_time(s):
    m = TIME_RE.search(s)
    if not m:
        return ""
    h, mi, ap = int(m.group(1)), m.group(2) or "00", m.group(3).lower()
    if not 1 <= h <= 12:
        return ""
    return f"{h}:{mi} {ap}.m."


class Rows(HTMLParser):
    """Anchors with their text, aria label, the text just before them, and the last heading above them."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items, self.buf, self.head, self._a, self._h = [], [], "", None, None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "a":
            self._a = {"href": d.get("href") or "", "aria": d.get("aria-label") or d.get("title") or "", "text": [],
                       "before": re.sub(r"\s+", " ", " ".join(self.buf[-12:]))[-160:], "head": self.head}
        elif tag in ("h1", "h2", "h3", "h4", "caption", "legend"):
            self._h = []

    def handle_endtag(self, tag):
        if tag == "a" and self._a is not None:
            self._a["text"] = re.sub(r"\s+", " ", " ".join(self._a["text"])).strip()
            self.items.append(self._a)
            self._a = None
        elif tag in ("h1", "h2", "h3", "h4", "caption", "legend") and self._h is not None:
            t = re.sub(r"\s+", " ", " ".join(self._h)).strip()
            if t and len(t) < 90 and not find_dates(t):
                self.head = t
            self._h = None

    def handle_data(self, data):
        if self._a is not None:
            self._a["text"].append(data)
        if self._h is not None:
            self._h.append(data)
        if data.strip():
            self.buf.append(data.strip())
            if len(self.buf) > 60:
                del self.buf[:30]


def window(d):
    t = datetime.date.today()
    return t - datetime.timedelta(days=0) <= d <= t + datetime.timedelta(days=75)


def clean_title(s, body):
    s = re.sub(r"\.?\s*View Agenda$", "", s, flags=re.I)
    for rx in DATE_RES:
        s = rx.sub("", s)
    s = re.sub(r"\b(agenda|regular|meeting|amended|revised|posted|pdf|html|view|download|final)\b", lambda m: m.group(0) if m.group(0).lower() in ("regular", "meeting") else "", s, flags=re.I)
    s = re.sub(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2}\b|\(\s*\)", "", s)
    s = re.sub(r"\s*[-–—|,:]+\s*$|^\s*[-–—|,:]+\s*", "", re.sub(r"\s+", " ", s)).strip()
    return (s or body)[:80]


MONTH_WORDS = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|"
                         r"jun|jul|aug|sep|sept|oct|nov|dec|monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun)\b\.?", re.I)


def good_title(t):
    """A meeting name worth showing: two real words at least, not a bare date, not cut off mid-phrase."""
    core = re.sub(r"\d+", " ", MONTH_WORDS.sub(" ", t or ""))
    words = [w for w in re.findall(r"[A-Za-z]{2,}", core)]
    return (len(words) >= 2 and "@" not in (t or "") and "http" not in (t or "").lower()
            and not re.search(r"\b(for|of|and|the|to|at|on|in|with)\s*$", t.strip(), re.I))


DROP = re.compile(r"cancel|postpone|quorum|party|celebration|holiday|closed|no meeting|rescheduled to|"
                  r"agendas? (?:&|and) minutes|^\d{4} agendas|archive|kids|canvas|paint|santa|tree lighting|story ?time|"
                  r"juror|jury duty|concert|movie|festival|parade|camp\b|class\b|yoga|zumba|bingo|craft", re.I)
LEAD = re.compile(r"^(?:click (?:to|here to) (?:open|view)\s+|(?:minutes|agendas?|notice|posted|amended|revised|the|of|and|for|re|draft|final|city\.|town\.)\b[.:,;\s-]*)+", re.I)
MEET = re.compile(r"council|board|commission|meeting|session|court|trustee|assembly|selectm|select ?board|hearing|committee|authority|"
                  r"agency|supervisor|legislat|alder|workshop|budget|freeholder|caucus|zoning|planning|p ?& ?z|regular|special|"
                  r"\bbo[estc]+\b|\bbot\b|mayor|vestry|annual town|town meeting|forum|panel|task force|advisory|appeals|review|"
                  r"conference|retreat|work ?shop|study", re.I)    # a row that names none of these is page furniture or an event
BODY_NAME = {"City": "City council", "Town": "Town council", "Village": "Village board", "Borough": "Borough council",
             "Township": "Township board", "County": "County commission", "Parish": "Parish council"}


def tidy(mt, kind, school):
    """Meetings fit to show: cancelled ones and parties dropped, names cut to the body and the kind of meeting."""
    out = []
    for m in mt or []:
        t = (m[2] or "").strip()
        if DROP.search(t) or not MEET.search(t):
            continue
        t = re.sub(r"\S+@\S+|https?://\S+", "", t)
        t = re.sub(r"\s*[-–]\s*(?:[A-Z][a-z]{2,8}\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4})\s*$", "", t)   # "Regular Council - Jan 12 2027"
        core = LEAD.sub("", re.sub(r"^\s*(city|town|village|county)\.\s*", "", t, flags=re.I)).strip()
        if core and core[0].islower():
            core = core[0].upper() + core[1:]
        if re.fullmatch(r"(?i)(next |upcoming )?(scheduled |regular |public )?(meeting|session)s?", core.strip()):
            core = ""                                 # "Next Scheduled Meeting" names no body: the body's own name serves
        if not good_title(core):
            core = "School board" if school else BODY_NAME.get(kind, "Meeting")
        if any(o[0] == m[0] and o[2].lower() == core[:80].lower() and o[1] == m[1] for o in out):
            continue
        tm = "" if m[1] in ("12:00 a.m.", "12 a.m.") else m[1]      # a midnight time is a calendar with no time set
        out.append([m[0], tm, core[:80]] + list(m[3:]))
    return out[:3]


def meetings_from_page(url, school):
    if not C.allowed(url):
        return []
    try:
        final, body, _ = C.get(url)
    except Exception:
        return []
    p = Rows()
    try:
        p.feed(body)
    except Exception:
        pass
    found = {}
    for a in p.items:
        href = urllib.parse.urljoin(final, html.unescape(a["href"].strip()))
        blob = " ".join([a["aria"], a["text"], href])
        ds = [d for d in find_dates(blob) if window(d)]
        if not ds:
            ds = [d for d in find_dates(a["before"]) if window(d)] if re.search(r"agenda", a["text"] + a["aria"] + href, re.I) else []
        if not ds:
            continue
        if NOT_MEETING.search(a["text"] + " " + a["aria"]) and "agenda" not in (a["text"] + a["aria"]).lower():
            continue
        if not re.search(r"agenda|meeting|session|hearing|council|commission|board|committee|viewfile", blob + " " + a["head"], re.I):
            continue
        d = min(ds)
        name = clean_title(a["aria"] or a["text"], "")
        if not good_title(name) or re.fullmatch(r"(next|upcoming|scheduled|current|regular|special|\s)*(meetings?)?", name, re.I):
            name = a["head"] if good_title(a["head"]) else ("Board meeting" if school else "Meeting")
        key = (d, name.lower()[:30])
        if key not in found:
            found[key] = [d.isoformat(), find_time(re.sub(r"posted.*", "", a["aria"] + " " + a["text"], flags=re.I)), name, href]
    return sorted(found.values())[:3]


def meetings_civicclerk(url):
    m = re.match(r"https?://([a-z0-9-]+)\.(?:portal\.)?civicclerk\.com", url, re.I)
    if not m:
        return []
    t = m.group(1)
    api = (f"https://{t}.api.civicclerk.com/v1/Events?$filter=startDateTime+ge+{datetime.date.today().isoformat()}"
           f"&$orderby=startDateTime+asc&$top=6")
    if not C.allowed(api):
        return []
    try:
        _, body, _ = C.get(api, "application/json")
        ev = json.loads(body).get("value", [])
    except Exception:
        return []
    out = []
    for e in ev:
        try:
            dt = datetime.datetime.fromisoformat(e["startDateTime"].replace("Z", "+00:00"))
        except Exception:
            continue
        if not window(dt.date()) or re.search(r"cancel|postpone", e.get("eventName") or "", re.I):
            continue
        out.append([dt.date().isoformat(), cc_time(dt), (e.get("eventName") or e.get("categoryName") or "Meeting")[:80],
                    f"https://{t}.portal.civicclerk.com/event/{e['id']}/overview"])
    if out:
        return out[:3]
    # nothing posted yet (December 19, 2026): the days its governing body met on over the last six months
    import seat_legistar
    since = (datetime.date.today() - datetime.timedelta(days=200)).isoformat()
    try:
        _, body, _ = C.get(f"https://{t}.api.civicclerk.com/v1/Events?$filter=startDateTime+ge+{since}"
                           f"&$orderby=startDateTime+asc&$top=300", "application/json")
        past = json.loads(body).get("value", [])
    except Exception:
        return []
    evs = []
    for e in past:
        try:
            dt = datetime.datetime.fromisoformat(e["startDateTime"].replace("Z", "+00:00"))
        except Exception:
            continue
        if not re.search(r"cancel|postpone", e.get("eventName") or "", re.I):
            evs.append((dt.date().isoformat(), cc_time(dt), e.get("eventName") or "", ""))
    rule = seat_legistar.infer(evs)
    return seat_legistar.project(rule, t, link=f"https://{t}.portal.civicclerk.com/") if rule else []


def _hist_project(evs, tenant, link):
    """The pattern's next dates, leaving out any that fall where the body took a break at the same time last year
    (a winter or summer recess) when the history reaches back that far."""
    import seat_legistar
    rule = seat_legistar.infer(evs)
    if not rule:
        return []
    mine = sorted(datetime.date.fromisoformat(e[0]) for e in evs if (e[2] or "").strip() == rule[0])
    out = []
    for m in seat_legistar.project(rule, tenant, link=link, count=8):
        d = datetime.date.fromisoformat(m[0])
        ago = d - datetime.timedelta(days=364)
        if mine and mine[0] <= ago - datetime.timedelta(days=14) and \
                not any(abs((x - ago).days) <= 10 for x in mine):
            continue
        out.append(m[:4] + [m[4].strip(" ,")] + m[5:])
    return out[:3]


def _ampm(t):
    m = re.match(r"(\d{1,2}):(\d\d)\s*([AP])", (t or "").upper())
    if not m:
        return ""
    h, mi, ap = int(m.group(1)), m.group(2), m.group(3)
    return f"{h}{':' + mi if mi != '00' else ''} {'a.m.' if ap == 'A' else 'p.m.'}"


def meetings_chicago(url=""):
    """Chicago's City Clerk eLMS (api.chicityclerkelms.chicago.gov): the next public meetings, City Council kept in view."""
    import zoneinfo
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            "https://api.chicityclerkelms.chicago.gov/meeting?sort=date%20desc&pageSize=60",
            headers={"User-Agent": "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat)", "Accept": "application/json"}),
            timeout=20).read().decode("utf-8", "replace"))
    except Exception:
        return []
    now, tz, out = datetime.datetime.now(datetime.timezone.utc), zoneinfo.ZoneInfo("America/Chicago"), []
    for m in d.get("data") or []:
        try:
            t = datetime.datetime.fromisoformat(m["date"])
        except Exception:
            continue
        if t < now or re.search(r"cancel|postpon", m.get("status") or "", re.I):
            continue
        lt = t.astimezone(tz)
        hm = lt.strftime("%I:%M").lstrip("0").replace(":00", "") + (" a.m." if lt.hour < 12 else " p.m.")
        loc = re.sub(r"\s+", " ", (m.get("location") or "").split(" - ")[0]).strip()[:90]
        out.append([lt.isoformat(), hm, (m.get("body") or "Meeting")[:80],
                    f"https://chicityclerkelms.chicago.gov/Meeting/?meetingId={m.get('meetingId', '')}"] + ([loc] if loc else []))
    out.sort(key=lambda m: m[0])
    for m in out:
        m[0] = m[0][:10]
    mt = out[:6]
    cc = next((m for m in out if m[2] == "City Council"), None)
    if cc and cc not in mt[:3]:
        mt = sorted(mt[:2] + [cc], key=lambda m: m[0])
    return mt


def _get_json(url):
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; RevereSocietyBot/1.0; +https://reveresociety.org/take-a-seat)",
        "Accept": "application/json"}), timeout=20).read().decode("utf-8", "replace"))


def meetings_civicweb(url):
    """CivicWeb and Diligent One portals: their own meetings service, upcoming meetings with time and place."""
    host = re.match(r"https?://([^/]+)", url or "")
    if not host:
        return []
    t = datetime.date.today()
    try:
        ev = _get_json(f"https://{host.group(1)}/Services/MeetingsService.svc/meetings?from={t}&to={t + datetime.timedelta(days=120)}")
    except Exception:
        return []
    out = []
    for e in sorted(ev or [], key=lambda e: e.get("MeetingDateTime") or ""):
        name = re.sub(r"\s*[-–]\s*\d{1,2} \w{3} \d{4}$", "", (e.get("Name") or e.get("MeetingTypeName") or "").strip())
        d = (e.get("MeetingDate") or "")[:10]
        if not d or d < t.isoformat() or re.search(r"cancel|postpon", name, re.I):
            continue
        loc = re.sub(r"\s+", " ", e.get("MeetingLocation") or "").strip()[:90]
        out.append([d, _ampm(e.get("MeetingTime") or ""), name[:80] or "Meeting",
                    f"https://{host.group(1)}/Portal/MeetingInformation.aspx?Id={e.get('Id')}"] + ([loc] if loc else []))
    if out:
        return out[:6]
    # nothing posted ahead (December 20, 2026): the governing body's pattern from its last six months
    try:
        past = _get_json(f"https://{host.group(1)}/Services/MeetingsService.svc/meetings?from={t - datetime.timedelta(days=200)}&to={t}")
    except Exception:
        return []
    evs = []
    for e in past or []:
        name = re.sub(r"\s*[-–]\s*\d{1,2} \w{3} \d{4}$", "", (e.get("Name") or e.get("MeetingTypeName") or "").strip())
        d = (e.get("MeetingDate") or "")[:10]
        if re.search(r"regular", name, re.I) and not re.search(r"council|commission|supervisors|trustees|board of", name, re.I):
            name = "Regular board of education"           # "Regular Board Meeting": the governing body under a name the finder knows
        if d and not re.search(r"cancel|postpon", name, re.I):
            evs.append((d, (e.get("MeetingTime") or "").upper(), name, re.sub(r"\s+", " ", e.get("MeetingLocation") or "").strip()[:90]))
    out = _hist_project(evs, "", f"https://{host.group(1)}/Portal/MeetingTypeList.aspx") if evs else []
    return [m[:2] + ["Regular board meeting" if m[2] == "Regular board of education" else m[2]] + m[3:] for m in out]


BB_ROW = re.compile(r"(\w+ \d{1,2}, \d{4}) at (\d{1,2}:\d{2} [AP]M) - ([^<\n]{1,90})\s*</div>.*?<td>\s*<div>(.*?)</div>.*?href=\"(/Public/Agenda/\d+\?meeting=\d+)\"", re.S)


def meetings_boardbook(url):
    """BoardBook (meetings.boardbook.org): the board's posted meetings, else the days its regular meetings fall on."""
    m = re.search(r"/Public/Organization/(\d+)", url or "")
    if not m:
        return []
    page = f"https://meetings.boardbook.org/Public/Organization/{m.group(1)}"
    try:
        body = urllib.request.urlopen(urllib.request.Request(page, headers={"User-Agent": "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"}), timeout=25).read().decode("utf-8", "replace")
    except Exception:
        return []
    t, up, hist = datetime.date.today(), [], []
    rows = []
    for chunk in body.split("<tr")[1:]:               # one row at a time: the whole-page pattern backtracked for minutes
        m2 = BB_ROW.search(chunk[:6000])
        if m2:
            rows.append(m2.groups())
    for ds, tm, name, loc, href in rows:
        try:
            d = datetime.datetime.strptime(ds, "%B %d, %Y").date()
        except ValueError:
            continue
        place = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", loc.split("<br")[0])).strip()[:90]
        name = html.unescape(name.strip())
        if d >= t and not re.search(r"cancel", name, re.I):
            up.append([d.isoformat(), _ampm(tm), name[:80], "https://meetings.boardbook.org" + href] + ([place] if place else []))
        elif re.search(r"regular", name, re.I):
            hist.append((d.isoformat(), tm, "School Board", place))
    if up:
        return sorted(up)[:6]
    import seat_legistar
    rule = seat_legistar.infer(hist)
    if rule:
        rule[0] = "Regular meeting"
        return seat_legistar.project(rule, "", t, link=page, flag=2)
    return []


def meetings_primegov(url):
    """PrimeGov's public portal API (December 19, 2026): the next meetings, or the governing body's pattern from this
    year's archive when nothing is posted yet."""
    m = re.match(r"https?://([a-z0-9-]+)\.primegov\.com", url or "", re.I)
    if not m:
        return []
    t = m.group(1).lower()
    base, link = f"https://{t}.primegov.com/api/v2/PublicPortal", f"https://{t}.primegov.com/public/portal"
    out = []
    try:
        _, body, _ = C.get(f"{base}/ListUpcomingMeetings", "application/json")
        for e in json.loads(body):
            d = (e.get("dateTime") or "")[:10]
            if re.match(r"\d{4}-\d\d-\d\d", d) and window(datetime.date.fromisoformat(d)) and not re.search(r"cancel", e.get("title") or "", re.I):
                loc = re.sub(r"\s+", " ", e.get("location") or "").strip()[:90]
                out.append([d, _ampm(e.get("time")), (e.get("title") or "Meeting")[:80], link] + ([loc] if loc else []))
    except Exception:
        pass
    if out:
        return sorted(out)[:3]
    evs, y = [], datetime.date.today().year
    for yr in (y, y - 1):
        try:
            _, body, _ = C.get(f"{base}/ListArchivedMeetings?year={yr}", "application/json")
            evs += [((e.get("dateTime") or "")[:10], _ampm(e.get("time")), e.get("title") or "",
                     re.sub(r"\s+", " ", e.get("location") or "").strip()[:90]) for e in json.loads(body)]
        except Exception:
            pass
    return _hist_project([e for e in evs if re.match(r"\d{4}-\d\d-\d\d", e[0])], t, link)


def meetings_escribe(url):
    """eScribe's public calendar (December 19, 2026): the next sixty days, or the pattern of the last two hundred."""
    m = re.match(r"https?://pub-([a-z0-9-]+)\.escribemeetings\.com", url or "", re.I)
    if not m:
        return []
    t = m.group(1).lower()
    root = f"https://pub-{t}.escribemeetings.com"
    today = datetime.date.today()

    def cal(a, b):
        req = urllib.request.Request(f"{root}/MeetingsCalendarView.aspx/GetCalendarMeetings",
                                     data=json.dumps({"calendarStartDate": a.isoformat(), "calendarEndDate": b.isoformat()}).encode(),
                                     headers={"User-Agent": C.UA, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=C.TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8", "replace")).get("d") or []

    def row(e):
        d, _, tm = (e.get("StartDate") or "").partition(" ")
        d = d.replace("/", "-")
        h = tm[:5]
        t12 = ""
        if re.match(r"\d\d:\d\d", h):
            hh, mm = int(h[:2]), h[3:5]
            t12 = f"{hh % 12 or 12}{':' + mm if mm != '00' else ''} {'a.m.' if hh < 12 else 'p.m.'}" if (hh or mm != '00') else ""
        return d, t12, (e.get("MeetingName") or "Meeting")[:80], re.sub(r"\s+", " ", e.get("Location") or "").strip()[:90]
    try:
        up = [row(e) for e in cal(today, today + datetime.timedelta(days=60)) if not re.search(r"cancel", e.get("MeetingName") or "", re.I)]
        out = [[d, tm, n, root] + ([l] if l else []) for d, tm, n, l in sorted(up) if re.match(r"\d{4}-\d\d-\d\d", d) and d >= today.isoformat()]
        if out:
            return out[:3]
        return _hist_project([row(e) for e in cal(today - datetime.timedelta(days=200), today)], t, root)
    except Exception:
        return []


def cc_time(dt):
    """CivicClerk stores local wall time with a Z; the date and hour read as written."""
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} {'a' if dt.hour < 12 else 'p'}.m." if (dt.hour or dt.minute) else ""


def meetings_granicus(url):
    """A Granicus ViewPublisher page's Upcoming Events table (December 19, 2026)."""
    m = re.match(r"(https?://[a-z0-9-]+\.granicus\.com)/(?:ViewPublisher|ViewPublisher\.php)", url, re.I)
    if not m:
        m = re.match(r"(https?://[a-z0-9-]+\.granicus\.com)/", url, re.I)
        if not m or not re.search(r"view_id=\d+", url):
            return []
        url = m.group(1) + "/ViewPublisher.php?" + re.search(r"view_id=\d+", url).group(0)
    try:
        final, body, _ = C.get(url)
    except Exception:
        return []
    i = body.find('id="upcoming-events-heading"')
    if i < 0:
        return []
    seg = body[i:body.find("</table>", i)]
    out = []
    for row in re.findall(r'<tr class="listingRow">(.*?)</tr>', seg, re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).replace("\xa0", " ").strip()
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) < 2:
            continue
        name = re.sub(r"^Event,\s*", "", cells[0]).strip()
        name = re.sub(r"^\d{1,2}/\d{1,2}/\d{2,4}\s+", "", name)
        dm = re.search(r"([A-Z][a-z]{2})\s*(\d{1,2}),\s*(\d{4})(?:\s*-\s*(\d{1,2}):(\d{2})\s*([AP])M)?", cells[1])
        if not dm or re.search(r"cancel|postpone", name, re.I):
            continue
        try:
            d = datetime.datetime.strptime(f"{dm.group(1)} {dm.group(2)} {dm.group(3)}", "%b %d %Y").date()
        except ValueError:
            continue
        if not window(d):
            continue
        tm = ""
        if dm.group(4):
            h, mi = int(dm.group(4)), dm.group(5)
            tm = f"{h}{':' + mi if mi != '00' else ''} {'a' if dm.group(6) == 'A' else 'p'}.m."
        link = re.search(r'href="([^"]*AgendaViewer[^"]*)"', row)
        lk = urllib.parse.urljoin(final, html.unescape(link.group(1))) if link else url
        out.append([d.isoformat(), tm, name[:80], lk])
    return out[:6]


def seats_granicus(gb):
    """Open seats from a Granicus Boards and Commissions portal's Vacancies page: [board, seats open now, link,
    terms ending by the date that closes the page's window, that date] (December 19, 2026)."""
    m = re.match(r"(https?://[a-z0-9-]+\.granicus\.com/boards/w/[0-9a-f]+)", gb or "", re.I)
    if not m:
        return []
    base = m.group(1)
    try:
        _, body, _ = C.get(base + "/vacancies")
    except Exception:
        return []
    host = re.match(r"https?://[^/]+", base).group(0)
    end = ""
    w = re.search(r"<h2>\s*[A-Z][a-z]{2} \d{1,2}, \d{4} to ([A-Z][a-z]{2} \d{1,2}, \d{4})\s*</h2>", body)
    if w:
        try:
            end = datetime.datetime.strptime(w.group(1), "%b %d, %Y").date().isoformat()
        except ValueError:
            pass
    out = []
    for blk in body.split("<div class='board-vacancy'>")[1:]:
        h = re.search(r"<h3>\s*<a[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", blk, re.S)
        if not h:
            continue
        name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h.group(2)))).strip()
        now = len(re.findall(r"<b>\s*Immediate Vacancy\s*</b>", blk))
        n2 = re.search(r"Immediate Vacancies:\s*</b>\s*(?:<br>)?\s*(\d+)", blk)
        if n2:
            now = max(now, int(n2.group(1)))
        soon = len(re.findall(r"<b>\s*Term Ending Soon\s*</b>", blk))
        if not now and not soon:
            continue
        out.append([name[:90], now, host + html.unescape(h.group(1))] + ([soon, end] if soon and end else []))
    out.sort(key=lambda v: (-v[1], -(v[3] if len(v) > 3 else 0)))
    return out[:40]


def granicus_board(url):
    """One board's Granicus widget (a /boards/w/HASH page that shows a single board, as Austin's do): [board, seats open
    now, link, terms expired] or None."""
    m = re.match(r"(https?://[a-z0-9-]+\.granicus\.com/boards/w/[0-9a-f]+)", url or "", re.I)
    if not m:
        return None
    try:
        _, body, _ = C.get(m.group(1) + "/vacancies")
    except Exception:
        return None
    if "board-vacancy" in body:                      # a portal of many boards: seats_granicus() reads those
        return None
    t = html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", body)))
    lines = [ln.strip() for ln in t.split("\n") if ln.strip()]
    try:
        name = lines[lines.index("Skip to main content") + 1]
    except (ValueError, IndexError):
        tt = re.search(r"<title>([^<]+)</title>", body)
        name = tt.group(1).split(":")[0].strip() if tt else ""
    now = re.search(r"(\d+)\s+Current Vacanc", t)
    exp = re.search(r"(\d+)\s+Terms? Expired", t)
    n, x = int(now.group(1)) if now else 0, int(exp.group(1)) if exp else 0
    if not name or name.lower() == "skip to main content":
        return None
    return [name[:90], n, m.group(1), x]


def seats_granicus_boards(boards_url, cap=160, depth=0):
    """A city whose boards page lists one page per board, each linking that board's own Granicus widget (Austin): read the
    list (all its pages), every board page, and every widget. Open seats come back board by board, largest first."""
    try:
        final, body, _ = C.get(boards_url)
    except Exception:
        return []
    base = urllib.parse.urlsplit(final)
    root = base.path.rstrip("/") + "/"
    pages, boards, seen = [body], [], set()
    for k in range(1, 20):                            # ?page=1, 2, ... while new boards appear
        if f"page={k}" not in body and k == 1:
            break
        try:
            _, b2, _ = C.get(f"{base.scheme}://{base.netloc}{base.path}?page={k}")
        except Exception:
            break
        n0 = len(set(re.findall(r'href="([^"]+)"', "".join(pages))))
        pages.append(b2)
        if len(set(re.findall(r'href="([^"]+)"', "".join(pages)))) == n0:
            break
    for pg in pages:
        for h in re.findall(r'href="([^"#?]+)"', pg):
            u = urllib.parse.urljoin(final, html.unescape(h))
            sp = urllib.parse.urlsplit(u)
            if sp.netloc == base.netloc and sp.path.startswith(root) and sp.path.rstrip("/") != root.rstrip("/") and u not in seen:
                seen.add(u); boards.append(u)
    if depth == 0:                                    # a hub page whose real list sits one level down (/boards-commissions/board)
        for u in boards:
            if re.search(r"/(boards?|commissions?|list|directory|all)/?$", urllib.parse.urlsplit(u).path, re.I):
                got = seats_granicus_boards(u, cap, 1)
                if got:
                    return got
    boards = sorted(boards, key=lambda u: -urllib.parse.urlsplit(u).path.count("/"))[:cap]
    if not boards:
        return []

    def widget(u):
        try:
            _, b, _ = C.get(u)
        except Exception:
            return None
        g = re.search(r'https?://[a-z0-9-]+\.granicus\.com/boards/w/[0-9a-f]+', b, re.I)
        return granicus_board(g.group(0)) if g else None
    from concurrent.futures import ThreadPoolExecutor
    first = [widget(u) for u in boards[:3]]           # a city that doesn't do this shows it in the first three
    if not any(first):
        return []
    with ThreadPoolExecutor(8) as ex:
        rest = list(ex.map(widget, boards[3:]))
    yr = datetime.date.today().year
    out = [r for r in first + rest if r and (r[1] or r[3])
           and not (re.match(r"(\d{4})\b", r[0]) and int(re.match(r"(\d{4})", r[0]).group(1)) < yr)]   # a 2024 commission is over
    out.sort(key=lambda v: (-v[1], -v[3]))
    return [v[:3] + ([v[3], "expired"] if v[3] else []) for v in out]


def meetings_iqm2(url):
    """IQM2 (Accela Meetings): the public calendar for the next four months, each row titled with its date and time,
    board, type, status and place."""
    m = re.match(r"(https?://[a-z0-9-]+\.iqm2\.com)", url, re.I)
    if not m:
        return []
    t0 = datetime.date.today()
    cal = f"{m.group(1)}/Citizens/Calendar.aspx?From={t0.month}/{t0.day}/{t0.year}&To=" + \
          (lambda e: f"{e.month}/{e.day}/{e.year}")(t0 + datetime.timedelta(days=120))
    if not C.allowed(cal):
        return []
    try:
        _, body, _ = C.get(cal)
    except Exception:
        return []
    rows = []
    for mid, title in re.findall(r'Detail_Meeting\.aspx\?ID=(\d+)"\s+title="([^"]+)"', body):
        t = html.unescape(title).replace("\r", "\n")
        f = dict(re.findall(r"(?m)^(Board|Type|Status):\s*(.+?)\s*$", t))
        if re.search(r"(?i)cancel|postpon", f.get("Status", "")):
            continue
        ds = [d for d in find_dates(t.split("\n")[0]) if window(d)]
        if not ds:
            continue
        board, kind = f.get("Board", "").strip(), f.get("Type", "").strip()
        name = board if not kind or re.search(r"(?i)regular", kind) else f"{board} {kind}".strip()
        place = " ".join(x.strip() for x in t.split("Status:")[-1].split("\n")[1:] if x.strip())[:90]
        rows.append([ds[0].isoformat(), find_time(t.split("\n")[0]), name or "Meeting",
                     f"{m.group(1)}/Citizens/Detail_Meeting.aspx?ID={mid}"] + ([place] if place else []))
    rows.sort()
    gov = [r for r in rows if re.search(r"(?i)council|supervisors|commissioners|board of (education|trustees)|school board|"
                                        r"county board|village board|town board|selectmen|aldermen", r[2])
           and not re.search(r"(?i)committee|subcommittee|work ?shop|study|special", r[2])]
    if gov and gov[0] not in rows[:3]:
        rows = sorted(rows[:2] + gov[:1])
    return rows[:3]


# A seat counts only when a roster says so in a short line of its own: "Vacant", "VACANT - term expires 2027",
# "Seat 3: Vacant", "Planning Commission (2 vacancies)". Sentences about how vacancies get filled never count.
CP_NOT = re.compile(r"zumba|yoga|bridge|pickleball|class|camp|story ?time|fitness|tai chi|bingo|craft|club|walk|run\b|race|"
                    r"concert|movie|festival|market|parade|holiday|closed|closure|trash|recycling|leaf|brush|pickup|registration|"
                    r"tour|workshop|book|library|senior|lunch|dance|swim|aerobic|zoo|museum|garden", re.I)
CP_YES = re.compile(r"council|commission|board|committee|authority|trustees|selectboard|select board|hearing|planning|zoning|"
                    r"meeting|session|assembly|court", re.I)


def meetings_civicplus(root):
    """A CivicPlus site's calendar feed: every event's date, time, and place. Only government meetings count."""
    feed = root.rstrip("/") + "/RSSFeed.aspx?ModID=58&CID=All-calendar.xml"
    if not C.allowed(feed):
        return []
    try:
        _, body, ct = C.get(feed, "application/rss+xml")
    except Exception:
        return []
    if "<rss" not in body[:400]:
        return []
    out = []
    for it in re.findall(r"<item>(.*?)</item>", body, re.S):
        t = re.search(r"<title>(.*?)</title>", it, re.S)
        dts = re.search(r"<calendarEvent:EventDates>(.*?)</calendarEvent:EventDates>", it, re.S)
        tm = re.search(r"<calendarEvent:EventTimes>(.*?)</calendarEvent:EventTimes>", it, re.S)
        loc = re.search(r"<calendarEvent:Location>(.*?)</calendarEvent:Location>", it, re.S)
        ln = re.search(r"<link>(.*?)</link>", it, re.S)
        if not (t and dts):
            continue
        title = html.unescape(t.group(1)).strip()
        if CP_NOT.search(title) or not CP_YES.search(title):
            continue
        ds = [d for d in find_dates(dts.group(1)) if window(d)]
        if not ds:
            continue
        place = html.unescape(re.sub(r"<[^>]+>", " ", loc.group(1))).strip() if loc else ""
        place = re.sub(r"\s+", " ", re.sub(r"([a-z])([A-Z0-9])", r"\1, \2", place))[:90]
        out.append([ds[0].isoformat(), find_time(tm.group(1)) if tm else "", title[:80], ln.group(1).strip() if ln else root, place])
    return sorted(out)[:3]


ORD = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "last": -1, "fifth": 5, "5th": 5}
DAYS = {d: i for i, d in enumerate(["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"])}
SCHED = re.compile(r"((?:the |regular(?:ly)? |meetings? (?:are|is) held |meets |meet )[^.]{0,40}?)"
                   r"\b(first|second|third|fourth|last|1st|2nd|3rd|4th)(?:\s*(?:,|and|&)\s*(first|second|third|fourth|last|1st|2nd|3rd|4th))?\s+"
                   r"(monday|tuesday|wednesday|thursday|friday)s?(?:\s+(?:evening|morning|night|afternoon)s?)?\s+(?:of\s+)?(?:each|every|the|every other)?\s*month"
                   r"(?:[^.]{0,40}?\b(\d{1,2}(?::\d{2})?\s*[ap]\.?\s*m\.?))?", re.I)
SUBJ = re.compile(r"((?:the )?(?:[A-Z][\w&'.-]*\s+){0,5}(?:Council|Commission|Board|Committee|Trustees|Selectboard|Commissioners|Court|Aldermen|Supervisors|Assembly))\s+(?:holds|meets|will meet|regularly meets|conducts)", re.S)


def nth_weekday(y, m, wd, n):
    import calendar
    days = [d for d in range(1, calendar.monthrange(y, m)[1] + 1) if datetime.date(y, m, d).weekday() == wd]
    try:
        return datetime.date(y, m, days[n - 1] if n > 0 else days[-1])
    except IndexError:
        return None


def schedule_from_text(text, fallback):
    """The next dates from a stated regular schedule: "meets the first and third Tuesday of each month at 7 p.m." """
    import seat_legistar
    m = SCHED.search(text)
    if not m:
        return []
    ns = [ORD[m.group(2).lower()]] + ([ORD[m.group(3).lower()]] if m.group(3) else [])
    wd = DAYS[m.group(4).lower()]
    tm = find_time(m.group(5) or "")
    subj = SUBJ.search(text[max(0, m.start() - 160): m.end()])
    name = re.sub(r"^the\s+", "", subj.group(1).strip(), flags=re.I) if subj else fallback
    tail = re.search(r"((?:City|Town|Village|County|Borough|Township|Common|School)\s+)?(?:Council|Commission|Board(?: of \w+)?|"
                     r"Trustees|Selectboard|Commissioners|Court|Aldermen|Supervisors|Assembly)$", name)
    if tail and len(name.split()) > 4:          # "Council Overview Council Notices City Council" was a menu run into the name
        name = tail.group(0)
    name = re.split(r"\s+The\s+", name)[-1]   # "Meetings The Town Council"
    t, out = datetime.date.today(), []
    for k in range(0, 3):
        y, mo = t.year + (t.month - 1 + k) // 12, (t.month - 1 + k) % 12 + 1
        for n in ns:
            d = nth_weekday(y, mo, wd, n)
            if d and window(d) and d not in seat_legistar.holidays(d.year):
                out.append(d)
    out = sorted(set(out))[:3]
    return [[d.isoformat(), tm, name[:80], "", "", 1] for d in out]


VAC_LINE = re.compile(r"^(?:(?:seat|position|district|ward|place|alternate|at[- ]large|member)\s*[#\w-]{0,6}\s*[:.,–—-]?\s*)?"
                      r"(?:vacant|vacancy|open seat|open position)(?:\s*seat)?\s*(?:$|[(\[,:;–—-]|\s+(?:term|until|exp|thru|through|\d))", re.I)
VAC_COUNT = re.compile(r"\((\d{1,2})\s+(?:vacancies|vacancy|openings?|open seats?|vacant seats?)\)", re.I)


def vacancies_in(chunks):
    n = 0
    for c in chunks:
        c = re.sub(r"\s+", " ", c).strip()
        if not c or len(c) > 80:
            continue
        if VAC_LINE.match(c):
            n += 1
        else:
            m = VAC_COUNT.search(c)
            if m:
                n += int(m.group(1))
    return min(n, 20)


class Tables(HTMLParser):
    """Every table as rows of cell text."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._t, self._r, self._c = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._t = []
        elif tag == "tr" and self._t is not None:
            self._r = []
        elif tag in ("td", "th") and self._r is not None:
            self._c = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._c is not None and self._r is not None:
            self._r.append(re.sub(r"\s+", " ", " ".join(self._c)).strip())
            self._c = None
        elif tag == "tr" and self._r is not None and self._t is not None:
            if self._r:
                self._t.append(self._r)
            self._r = None
        elif tag == "table" and self._t is not None:
            self.tables.append(self._t)
            self._t = None

    def handle_data(self, data):
        if self._c is not None:
            self._c.append(data)


FILLED = re.compile(r"(all )?vacancies[^.]{0,60}have been filled|no (current |open )?(vacancies|openings)|there are (currently )?no (vacancies|openings)", re.I)


def table_seats(body):
    """A table with a vacancies column: [board, count] for each row that shows one."""
    t = Tables()
    try:
        t.feed(body)
    except Exception:
        return []
    out = []
    for rows in t.tables:
        if len(rows) < 2:
            continue
        head = rows[0]
        col = next((k for k, h in enumerate(head) if re.search(r"vacanc|openings|open seats|positions open", h, re.I)), None)
        if col is None or col == 0:
            continue
        for r in rows[1:]:
            if len(r) <= col:
                continue
            m = re.match(r"\s*(\d{1,2})\b", r[col])
            if m and int(m.group(1)) > 0 and 3 < len(r[0]) < 90:
                out.append([r[0], int(m.group(1))])
    return out[:20]


BOARD_LINK = re.compile(r"board|commission|committee|authority|council|panel|task force|trust|agency|district|advisory", re.I)
BOARD_SKIP = re.compile(r"agenda|minutes|meeting|calendar|apply|application|form|video|news|budget|bid|job|career|pdf|vacancy dashboard|"
                        r"brand|style guide|previous|archive|history|policy|policies|handbook|"
                        r"city council|town council|county board|board of (county )?commissioners|school board|board of education|"
                        r"board of trustees|board of directors|commissioners court|board of supervisors", re.I)


GENERIC = re.compile(r"^(\.\.\.\s*)?(more|learn more|read more|view|details|more (committee |board )?details|click here|board members|members|roster|clerk of the board)\b", re.I)


def board_name(link_text, page_title):
    t = re.sub(r"^(learn more about|view full content of:?|more about|about)\s+(the\s+)?", "", link_text.strip(), flags=re.I)
    if GENERIC.match(t) or len(t) < 4:
        t = re.split(r"\s+[|–—-]\s+|\s*\|\s*", page_title.strip())[0]
    return re.sub(r"\s+", " ", t).strip()[:80]


def seats(boards_url, home):
    """Open seats the government's own pages list, board by board."""
    if not C.allowed(boards_url):
        return []
    try:
        final, body, _ = C.get(boards_url)
    except Exception:
        return []
    p = C.Links()
    try:
        p.feed(body)
    except Exception:
        pass
    out = []
    if FILLED.search(" ".join(p.text)):
        return []
    tab = table_seats(body)
    if tab:
        return [[name, k, final] for name, k in tab if k <= 12][:8]
    n = vacancies_in(p.text)
    subs, seen = [], set()
    for href, t in p.links:
        u = urllib.parse.urljoin(final, html.unescape((href or "").strip())).split("#")[0]
        if not u.startswith("http") or u in seen or u == final or not C.same_site(u, final) or urllib.parse.urlsplit(u).path in ("", "/"):
            continue
        if BOARD_LINK.search(t) and not BOARD_SKIP.search(t) and 4 < len(t) < 90 and not u.lower().endswith(".pdf"):
            seen.add(u)
            subs.append((t, u))
    per = []
    for t, u in subs[:12]:
        g, _ = C.page(u)
        if not g:
            continue
        if FILLED.search(" ".join(g[1].text)):
            continue
        k = vacancies_in(g[1].text)
        if k and k <= 12:
            per.append([board_name(t, g[1].title), k, u])
    if per:
        out = sorted(per, key=lambda x: -x[1])
    elif n:
        out = [["", n, final]]          # the boards page itself lists the openings
    return out[:8]


MEMBERS = re.compile(r"^(meet (the|your) |our |the |your )?(city council|town council|village board|council members?|councilmembers|"
                     r"mayor (and|&) (city )?council|board of (county )?commissioners|county commissioners|commissioners court|"
                     r"county board( members)?|board of supervisors|board members|board of (education|trustees|directors)|school board( members)?|"
                     r"trustees|select ?board|board of selectmen|elected officials|aldermen|board of aldermen|common council|"
                     r"city commission|town board|township (board|trustees|supervisors)|board of trustees members)$", re.I)


# on a body's own page, the link to its roster
MEMBERS_IN = re.compile(r"^(meet the |our |the )?(members|board members|council members|trustees|commissioners|meet the (board|council)|"
                        r"elected officials|who we are)$", re.I)


def members_link(home, pattern=None):
    g, _ = C.page(home)
    if not g:
        return ""
    best = ""
    for href, t in g[1].links:
        if (pattern or MEMBERS).match((t or "").strip()):
            u = urllib.parse.urljoin(g[0], html.unescape((href or "").strip()))
            if u.startswith("http") and C.same_site(u, g[0]) and not u.lower().endswith(".pdf"):
                best = u
                break
    return best


CIVICPLUS = re.compile(r"/agendacenter|/\d{2,5}/[A-Z][\w-]+$|civicplus", re.I)


def page_text(u):
    g, _ = C.page(u) if u else (None, "")
    return (" ".join(x.strip() for x in g[1].text if x.strip() and len(x) < 1500)) if g else ""


def deep_one(b, c):
    school = b["id"][0] == "s"
    rec = {"dk": datetime.date.today().isoformat()}
    a, home = c.get("a", ""), c.get("h", "")
    mt = []
    if a and "civicclerk" in a:
        mt = meetings_civicclerk(a)
    elif a and "iqm2.com" in a:
        mt = meetings_iqm2(a)
    elif a and "granicus.com" in a:
        mt = meetings_granicus(a)
    elif a and "primegov.com" in a:
        mt = meetings_primegov(a)
    elif a and "chicityclerkelms" in a:
        mt = meetings_chicago(a)
    elif a and re.search(r"civicweb\.net|diligentoneplatform\.com", a):
        mt = meetings_civicweb(a)
    elif a and "boardbook.org" in a:
        mt = meetings_boardbook(a)
    elif a and "escribemeetings.com" in a:
        mt = meetings_escribe(a)
    if not mt and home and (CIVICPLUS.search(a) or CIVICPLUS.search(c.get("b", "")) or c.get("ap") == "civicplus"):
        mt = meetings_civicplus(re.match(r"https?://[^/]+", home).group(0))
    if not mt and a and not re.search(r"legistar|boarddocs|granicus|primegov|escribemeetings|chicityclerkelms|civicweb|diligentoneplatform|boardbook", a, re.I):
        mt = meetings_from_page(a, school)
    if c.get("h"):
        mb = members_link(c["h"])
        if mb:
            rec["mb"] = mb
            try:
                import seat_people
                pp = seat_people.people(mb)
                if not pp:              # the roster one page further in (Austin ISD: /board, then its Members link)
                    sub = members_link(mb, MEMBERS_IN)
                    if sub and sub != mb:
                        pp = seat_people.people(sub)
                        if pp:
                            rec["mb"] = sub
                if pp:
                    rec["pp"] = pp
            except Exception:
                pass
    if not mt:                      # a stated regular schedule, on the members page or the agendas page
        body = {"City": "City council", "Town": "Town council", "Village": "Village board", "Borough": "Borough council",
                "Township": "Township board", "County": "County commission", "Parish": "Parish council"}.get(b.get("k", ""), "Board" if school else "Council")
        for u in (rec.get("mb", ""), a if a and not re.search(r"legistar|boarddocs|granicus|civicclerk", a, re.I) else ""):
            if u:
                mt = schedule_from_text(page_text(u), body)
                if mt:
                    for m in mt:
                        m[3] = u
                    break
    mt = tidy(mt, b.get("k", ""), school)
    if mt:
        rec["mt"] = mt
    if c.get("gb"):
        sv = seats_granicus(c["gb"])
        if sv:
            rec["sv"] = sv
    elif c.get("b"):
        sv = seats(c["b"], c.get("h", ""))
        if not sv:
            sv = seats_granicus_boards(c["b"])
        if sv:
            rec["sv"] = sv
    return rec


def main():
    a = sys.argv[1:]
    dirf, crawlfs, dst = a[0], a[1].split(","), a[2]
    opt = dict(zip(a[3::2], a[4::2]))
    minpop, kinds = int(opt.get("--min-pop", 0)), opt.get("--kinds", "cpms")
    threads, minutes = int(opt.get("--threads", 16)), float(opt.get("--minutes", 10 ** 6))
    d = {b["id"]: b for b in json.load(open(dirf))}
    crawl = {}
    for f in crawlfs:
        crawl.update(json.load(open(f)))
    try:
        done = json.load(open(dst))
    except Exception:
        done = {}
    todo = [i for i, c in crawl.items() if i in d and "e" not in c and i not in done and i[0] in kinds
            and (d[i]["pop"] >= minpop or i[0] == "s") and (c.get("a") or c.get("b"))]
    todo.sort(key=lambda i: -d[i]["pop"])
    print(len(todo), "to read,", len(done), "done", flush=True)
    t0, n, lock, stop = time.time(), 0, threading.Lock(), threading.Event()

    def work(i):
        if stop.is_set() or time.time() - t0 > minutes * 60:
            stop.set()
            return i, None
        try:
            return i, deep_one(d[i], crawl[i])
        except Exception as e:
            return i, {"dk": datetime.date.today().isoformat(), "de": type(e).__name__}

    with ThreadPoolExecutor(threads) as ex:
        for f in as_completed([ex.submit(work, i) for i in todo]):
            i, r = f.result()
            if r is None:
                continue
            with lock:
                done[i] = r
                n += 1
                if n % 200 == 0:
                    json.dump(done, open(dst, "w"))
                    print(n, round(time.time() - t0), "s", flush=True)
    json.dump(done, open(dst, "w"))
    print("done", n, round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
