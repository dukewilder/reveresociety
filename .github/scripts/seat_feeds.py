"""Take a Seat: meetings from the public calendars governments publish on their own sites (December 20, 2026).

A school district or town that posts no agendas service often keeps its board meetings on a calendar: an Apptegy
(Thrillshare) site's events, an embedded Google Calendar, an iCalendar (.ics) subscription link, a WordPress events
calendar (The Events Calendar's REST feed), or schema.org Event markup on the page itself. This module finds those
feeds on a government's own pages (discover) and reads them (read): the governing body's next meetings, and its
regular pattern worked out from the last six months when nothing is posted ahead.

Feeds found are kept in data/seat/feeds.json {"f": {"ST:id": [[type, ref], ...]}} so the nightly relay reads one
request per feed. Every request goes out as RevereSocietyBot; a site that refuses is left alone.

  python3 seat_feeds.py discover <data dir> <out.jsonl> [threads]   find feeds for governments with no meetings ahead
  python3 seat_feeds.py read <data dir> <out.jsonl> [threads]       read every registered feed
  python3 seat_feeds.py apply <data dir> <in.jsonl> ...             write feeds, meetings and patterns into data/seat
"""
import datetime, html, json, os, re, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_crawl as C

TODAY = datetime.date.today()
AHEAD = 75
BACK = 200
WD = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}

# ------------------------------------------------------------------ which events are a governing body's meetings
SCHOOL_YES = re.compile(r"\b(board of (?:education|trustees|directors|school directors|school trustees|ed)|school board|school committee|"
                        r"\bbo[e]\b|\bbot\b|board (?:regular |special |business |work |study )?(?:meeting|session|workshop|retreat)|"
                        r"regular (?:board )?meeting|board mtg|trustees? meeting|work session|study session)\b", re.I)
SCHOOL_NOT = re.compile(r"fire|water|library|park|booster|athletic|pta\b|pto\b|ptsa|ptc\b|foundation|alumni|parent|student council|band|choir|senior|"
                        r"booster|club|library board|advisory|interview|scholarship|graduation|banquet|board games?|skate ?board|"
                        r"surf ?board|key ?board|chalk ?board|vision board|dash ?board|school site council|sports|tournament|"
                        r"\bvs\.?\b|@", re.I)
GOV_YES = re.compile(r"\b(?:city|town|village|borough|township|county|parish|common)\s+(council|commission|board|meeting)|"
                     r"board of (?:trustees|supervisors|commissioners|aldermen|selectmen|selectpersons|chosen freeholders|county commissioners)|"
                     r"select ?board|selectmen|aldermen|commissioners'? court|fiscal court|quorum court|police jury|county court|"
                     r"council (?:regular |special |work )?(?:meeting|session|workshop)|regular (?:council |board |commission )?meeting|"
                     r"town meeting|commissioners meeting|county commission|supervisors meeting|trustees meeting|legislature|"
                     r"\bcouncil\b|\bbocc\b|board of county|county board", re.I)
OTHER_YES = re.compile(r"planning (?:commission|board)|zoning|board of (?:adjustment|appeals|health|review)|commission\b|committee meeting|"
                       r"authority meeting|historic|parks? (?:and|&) rec\w* (?:board|commission|advisory)|public hearing", re.I)
GOV_NOT = re.compile(r"\bfile\b|election|if needed|if necessary|tentative(?!ly)|appreciation|recognition|awareness|month\b|week\b|deadline|filing|election day|candidate|cancel|postpon|no meeting|rescheduled to|party|celebrat|holiday|closed\b|festival|parade|concert|movie|"
                     r"santa|tree lighting|yoga|zumba|bingo|craft|story ?time|camp\b|class\b|tournament|market|5k|run\b|walk\b|"
                     r"trash|recycl|pickup|collection|leaf|brush|shred|vaccin|clinic|blood drive|food|dinner|breakfast|lunch|"
                     r"youth council|student|library\b(?! board)|church|club|chamber|rotary|lions|vfw|legion|scout", re.I)


NOT_BODY = re.compile(r"planning|zoning|park|library|historic|housing|ethics|appeal|adjustment|arts|tree|beautif|cemetery|airport|"
                      r"utilit|water|sewer|cable|museum|senior|economic|development|tourism|recreation|personnel|civil service|"
                      r"pension|advisory|committee|task force|loan|fund|alliance|authority|district board|fire|police|health|"
                      r"cultural|transit|port\b|bridge|solid waste|landfill|conservation|watershed|drainage", re.I)


def is_meeting(title, kind, school):
    t = (title or "").strip()
    if not t or GOV_NOT.search(t):
        return 0
    if school:
        return 2 if SCHOOL_YES.search(t) and not SCHOOL_NOT.search(t) else 0
    if GOV_YES.search(t) and not NOT_BODY.search(t):
        return 2
    return 1 if OTHER_YES.search(t) else 0


def fmt_time(h, m):
    if h == 0 and m == 0:
        return ""
    hh = h % 12 or 12
    return f"{hh}:{m:02d} {'a.m.' if h < 12 else 'p.m.'}" if m else f"{hh} {'a.m.' if h < 12 else 'p.m.'}"


# ------------------------------------------------------------------ time zones (the relay's Python may lack tzdata)
TZ = {"AL": -6, "AK": -9, "AZ": -7, "AR": -6, "CA": -8, "CO": -7, "CT": -5, "DE": -5, "DC": -5, "FL": -5, "GA": -5, "HI": -10,
      "ID": -7, "IL": -6, "IN": -5, "IA": -6, "KS": -6, "KY": -5, "LA": -6, "ME": -5, "MD": -5, "MA": -5, "MI": -5, "MN": -6,
      "MS": -6, "MO": -6, "MT": -7, "NE": -6, "NV": -8, "NH": -5, "NJ": -5, "NM": -7, "NY": -5, "NC": -5, "ND": -6, "OH": -5,
      "OK": -6, "OR": -8, "PA": -5, "RI": -5, "SC": -5, "SD": -6, "TN": -6, "TX": -6, "UT": -7, "VT": -5, "VA": -5, "WA": -8,
      "WV": -5, "WI": -6, "WY": -7, "PR": -4}


def local(dt, st):
    """A UTC time to the place's wall clock, with daylight time from the second Sunday of March to the first of November."""
    off = TZ.get(st, -6)
    y = dt.year
    start = datetime.datetime(y, 3, 8 + (6 - datetime.date(y, 3, 8).weekday()) % 7, 2) - datetime.timedelta(hours=off)
    end = datetime.datetime(y, 11, 1 + (6 - datetime.date(y, 11, 1).weekday()) % 7, 2) - datetime.timedelta(hours=off + 1)
    if st not in ("AZ", "HI", "PR") and start <= dt < end:
        off += 1
    return dt + datetime.timedelta(hours=off)


# ------------------------------------------------------------------ iCalendar, with the recurrence rules boards use
def _ics_dt(val, params, st, caltz_utc):
    val = val.strip()
    if re.fullmatch(r"\d{8}", val):
        return datetime.datetime.strptime(val, "%Y%m%d"), True
    m = re.match(r"(\d{8})T(\d{4,6})(Z?)", val)
    if not m:
        return None, False
    dt = datetime.datetime.strptime(m.group(1) + m.group(2)[:4], "%Y%m%d%H%M")
    if m.group(3) == "Z":
        dt = local(dt, st)
    return dt, False


def _nth(y, mo, wd, n):
    if n > 0:
        d = datetime.date(y, mo, 1)
        d += datetime.timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))
        return d if d.month == mo else None
    nxt = datetime.date(y + (mo == 12), mo % 12 + 1, 1)
    d = nxt - datetime.timedelta(days=1)
    d -= datetime.timedelta(days=(d.weekday() - wd) % 7 + 7 * (-n - 1))
    return d if d.month == mo else None


def expand(start, rule, lo, hi, exdates):
    """Dates of a recurring event between lo and hi (dates). Weekly, monthly by weekday or day, daily, yearly."""
    p = dict(kv.split("=", 1) for kv in rule.split(";") if "=" in kv)
    freq, iv = p.get("FREQ", ""), int(p.get("INTERVAL", "1") or 1)
    until = None
    if p.get("UNTIL"):
        until = datetime.datetime.strptime(p["UNTIL"][:8], "%Y%m%d").date()
    count = int(p["COUNT"]) if p.get("COUNT", "").isdigit() else None
    byday = [x for x in p.get("BYDAY", "").split(",") if x]
    setpos = int(p["BYSETPOS"]) if re.fullmatch(r"-?\d", p.get("BYSETPOS", "")) else None
    bymd = [int(x) for x in p.get("BYMONTHDAY", "").split(",") if re.fullmatch(r"-?\d+", x)]
    s0 = start.date()
    out, n = [], 0
    hi2 = min(hi, until) if until else hi

    def emit(d):
        nonlocal n
        if d < s0:
            return True
        n += 1
        if count and n > count:
            return False
        if lo <= d <= hi2 and d not in exdates:
            out.append(d)
        return d <= hi2

    if freq == "WEEKLY":
        days = sorted(WD[x[-2:]] for x in byday) if byday else [s0.weekday()]
        wk0 = s0 - datetime.timedelta(days=s0.weekday())
        k = 0
        while True:
            wk = wk0 + datetime.timedelta(weeks=k * iv)
            if wk > hi2:
                break
            for wd in days:
                if not emit(wk + datetime.timedelta(days=wd)):
                    return out
            k += 1
            if k > 2000:
                break
    elif freq == "MONTHLY":
        y, mo, k = s0.year, s0.month, 0
        while datetime.date(y, mo, 1) <= hi2 and k < 600:
            ds = []
            if byday:
                for x in byday:
                    m = re.fullmatch(r"([+-]?\d)?([A-Z]{2})", x)
                    if not m or m.group(2) not in WD:
                        continue
                    if m.group(1):
                        d = _nth(y, mo, WD[m.group(2)], int(m.group(1)))
                        ds += [d] if d else []
                    else:
                        d = datetime.date(y, mo, 1)
                        while d.month == mo:
                            if d.weekday() == WD[m.group(2)]:
                                ds.append(d)
                            d += datetime.timedelta(days=1)
                ds = sorted(ds)
                if setpos and ds:
                    ds = [ds[setpos - 1 if setpos > 0 else setpos]] if abs(setpos) <= len(ds) else []
            else:
                for md in bymd or [s0.day]:
                    try:
                        ds.append(datetime.date(y, mo, md) if md > 0 else
                                  datetime.date(y + (mo == 12), mo % 12 + 1, 1) + datetime.timedelta(days=md))
                    except ValueError:
                        pass
            for d in sorted(ds):
                if not emit(d):
                    return out
            k += 1
            mo += iv
            while mo > 12:
                mo -= 12; y += 1
    elif freq == "DAILY":
        d, k = s0, 0
        while d <= hi2 and k < 3000:
            if not emit(d):
                return out
            d += datetime.timedelta(days=iv); k += 1
    elif freq == "YEARLY":
        for y in range(s0.year, hi2.year + 1, iv):
            try:
                if not emit(s0.replace(year=y)):
                    return out
            except ValueError:
                pass
    return out


def parse_ics(text, st, link):
    """Every event in [lo, hi]: (date, time, title, place, link). Overridden and cancelled instances are left out."""
    text = re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n"))
    lo, hi = TODAY - datetime.timedelta(days=BACK), TODAY + datetime.timedelta(days=AHEAD)
    events, overrides = [], set()
    for blk in re.findall(r"BEGIN:VEVENT\n(.*?)END:VEVENT", text, re.S):
        props = {}
        for line in blk.split("\n"):
            m = re.match(r"([A-Z-]+)((?:;[^:]*)?):(.*)", line)
            if m:
                props.setdefault(m.group(1), []).append((m.group(2), m.group(3)))
        g = lambda k: props.get(k, [("", "")])[0]
        if g("STATUS")[1].strip().upper() == "CANCELLED":
            if "RECURRENCE-ID" in props:
                rid, _ = _ics_dt(g("RECURRENCE-ID")[1], g("RECURRENCE-ID")[0], st, False)
                if rid:
                    overrides.add((g("UID")[1], rid.date()))
            continue
        dt, allday = _ics_dt(g("DTSTART")[1], g("DTSTART")[0], st, False)
        if not dt:
            continue
        uid = g("UID")[1]
        title = re.sub(r"\\([,;nN\\])", lambda m: {"n": " ", "N": " "}.get(m.group(1), m.group(1)), g("SUMMARY")[1]).strip()
        place = re.sub(r"\\([,;nN\\])", lambda m: {"n": ", ", "N": ", "}.get(m.group(1), m.group(1)), g("LOCATION")[1]).strip()
        url = g("URL")[1].strip() or link
        tm = "" if allday else fmt_time(dt.hour, dt.minute)
        if "RECURRENCE-ID" in props:
            rid, _ = _ics_dt(g("RECURRENCE-ID")[1], g("RECURRENCE-ID")[0], st, False)
            if rid:
                overrides.add((uid, rid.date()))
        if "RRULE" in props:
            ex = set()
            for _, v in props.get("EXDATE", []):
                for x in v.split(","):
                    d, _ = _ics_dt(x, "", st, False)
                    if d:
                        ex.add(d.date())
            for d in expand(dt, g("RRULE")[1], lo, hi, ex):
                events.append([d, tm, title, place, url, uid, True])
        elif lo <= dt.date() <= hi:
            events.append([dt.date(), tm, title, place, url, uid, False])
    return [(e[0], e[1], e[2], e[3], e[4]) for e in events if not (e[6] and (e[5], e[0]) in overrides)]


# ------------------------------------------------------------------ readers: each returns [(date, time, title, place, link)]
def _get(url, accept="*/*"):
    try:
        final, body, _ = C.get(url, accept)
        return final, body
    except Exception:
        return None, ""


def read_ics(ref, st):
    url = re.sub(r"^webcal://", "https://", ref)
    _, body = _get(url, "text/calendar,*/*")
    return parse_ics(body, st, url) if "BEGIN:VCALENDAR" in body[:2000] else []


def read_gcal(ref, st):
    url = f"https://calendar.google.com/calendar/ical/{urllib.parse.quote(ref, safe='@.')}/public/basic.ics"
    link = f"https://calendar.google.com/calendar/embed?src={urllib.parse.quote(ref, safe='@.')}"
    _, body = _get(url, "text/calendar")
    return parse_ics(body, st, link) if "BEGIN:VCALENDAR" in body[:2000] else []


APPTEGY = "https://thrillshare-cmsv2.services.thrillshare.com/api/v4/o/{}/cms/events"


def read_apptegy(ref, st):
    org, _, site = ref.partition("|")
    out = []
    for start in ((TODAY - datetime.timedelta(days=BACK)).isoformat(), TODAY.isoformat()):
        for term in ("board", "council", "meeting"):
            _, body = _get(APPTEGY.format(org) + f"?search={term}&page_size=200&start_date={start}", "application/json")
            try:
                evs = json.loads(body).get("events", [])
            except Exception:
                evs = []
            for e in evs:
                m = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})", e.get("start_at") or "")
                if not m:
                    continue
                d = datetime.date.fromisoformat(m.group(1))
                if not (TODAY - datetime.timedelta(days=BACK) <= d <= TODAY + datetime.timedelta(days=AHEAD)):
                    continue
                tm = "" if e.get("all_day") else fmt_time(int(m.group(2)), int(m.group(3)))
                v, a = (e.get("venue") or "").strip(), (e.get("address") or "").strip()
                place = (a if v and v in a else v if a and a in v else ", ".join(x for x in (v, a) if x))[:120]
                link = (site.rstrip("/") + f"/events?id={e['id']}") if site else ""
                out.append((d, tm, (e.get("title") or "").strip(), place, link or site))
            if evs and term == "board":
                break
        if start == TODAY.isoformat():
            break
    return out


def read_tribe(ref, st):
    out = []
    for start, end in (((TODAY - datetime.timedelta(days=BACK)).isoformat(), TODAY.isoformat()),
                       (TODAY.isoformat(), (TODAY + datetime.timedelta(days=AHEAD)).isoformat())):
        _, body = _get(ref.rstrip("/") + f"/wp-json/tribe/events/v1/events?start_date={start}&end_date={end}"
                       f"&per_page=50&search=meeting", "application/json")
        try:
            evs = json.loads(body).get("events", [])
        except Exception:
            evs = []
        for e in evs:
            m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})", e.get("start_date") or "")
            if not m:
                continue
            ven = e.get("venue") or {}
            place = ", ".join(x for x in ((ven.get("venue") if isinstance(ven, dict) else ""),
                                          (ven.get("address") if isinstance(ven, dict) else "")) if x)
            out.append((datetime.date.fromisoformat(m.group(1)), "" if e.get("all_day") else fmt_time(int(m.group(2)), int(m.group(3))),
                        html.unescape(re.sub(r"<[^>]+>", "", e.get("title") or "")).strip(), html.unescape(place)[:120],
                        e.get("url") or ref))
    return out


def jsonld_events(body, page_url):
    out = []
    for blk in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', body, re.S | re.I):
        try:
            data = json.loads(blk.strip())
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x; continue
            if not isinstance(x, dict):
                continue
            if "@graph" in x:
                stack += x["@graph"] if isinstance(x["@graph"], list) else [x["@graph"]]
            if "Event" in str(x.get("@type", "")):
                m = re.match(r"(\d{4}-\d{2}-\d{2})(?:T(\d{2}):(\d{2}))?", str(x.get("startDate") or ""))
                if not m:
                    continue
                loc = x.get("location") or {}
                if isinstance(loc, list):
                    loc = loc[0] if loc else {}
                place = loc.get("name", "") if isinstance(loc, dict) else str(loc)
                out.append((datetime.date.fromisoformat(m.group(1)), fmt_time(int(m.group(2)), int(m.group(3))) if m.group(2) else "",
                            html.unescape(str(x.get("name") or "")).strip(), html.unescape(place or "")[:120], x.get("url") or page_url))
    return out


def read_jsonld(ref, st):
    _, body = _get(ref, "text/html")
    return jsonld_events(body, ref)


def read_agendacenter(ref, st):
    """A CivicPlus Agenda Center: each category's agendas for its latest year, dated by the meeting."""
    _, body = _get(ref.rstrip("/") + "/AgendaCenter", "text/html")
    out = []
    for sec in re.split(r"<h2\b", body)[1:]:
        name = html.unescape(re.sub(r"<[^>]+>|\s+", " ", sec.split("</h2>", 1)[0].split(">", 1)[-1])).strip()
        for m in re.finditer(r'aria-label="Agenda for ([A-Z][a-z]+ \d{1,2}, 20\d\d)"', sec):
            try:
                d = datetime.datetime.strptime(m.group(1), "%B %d, %Y").date()
            except ValueError:
                continue
            out.append((d, "", name, "", ref.rstrip("/") + "/AgendaCenter"))
    return out


DATE2 = re.compile(r"(?<![\d/])(\d{1,2})[-._](\d{1,2})[-._](\d{2})(?![\d])")


def read_agendalist(ref, st):
    """An agendas page of dated documents: each agenda's date, named for the page's own body. Meetings listed on a page
    that serves several bodies carry the body in the link; a page for one body (its title says which) lends its name."""
    import seat_deep as D
    final, body = _get(ref, "text/html")
    if not body:
        return []
    title = html.unescape(re.sub(r"<[^>]+>|\s+", " ", " ".join(re.findall(r"<title[^>]*>(.*?)</title>|<h1[^>]*>(.*?)</h1>",
                                                                            body, re.S | re.I)[0] if re.search(r"<title|<h1", body, re.I) else "")))
    out = []
    for href, txt in CAL_LINK.findall(body):
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", txt)).strip()
        both = t + " " + urllib.parse.unquote(href)
        if not re.search(r"agenda|minutes|packet", both, re.I) or re.search(r"cancel", both, re.I):
            continue
        ds = D.find_dates(both)
        if not ds:
            for m in DATE2.finditer(both):
                try:
                    ds.append(datetime.date(2000 + int(m.group(3)), int(m.group(1)), int(m.group(2))))
                except ValueError:
                    pass
        if not ds:
            continue
        name = re.sub(r"(?i)\b(agenda|minutes|packet|pdf|regular|meeting)\b|[\d/._-]+", " ", t)
        name = re.sub(r"\s+", " ", name).strip(" ,-|")
        out.append((ds[0], "", t if GOV_YES.search(t) else (name if len(name) > 3 and GOV_YES.search(name) else title or "Council"),
                    "", urllib.parse.urljoin(final or ref, html.unescape(href))))
    return out


RI_OM = "https://opengov.sos.ri.gov/OpenMeetingsPublic/OpenMeetingDashboard?subtopmenuId=201&EntityID="


def read_riom(ref, st):
    """Rhode Island's Open Meetings portal, where every public body in the state posts its notices: one body's meetings."""
    eid, _, name = ref.partition("|")
    _, body = _get(RI_OM + eid, "text/html")
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        txt = " ".join(cells)
        m = re.match(r"(20\d{6})\d{6}\b", txt)
        t = re.search(r"\b(\d{1,2}):(\d{2})\s*([AP]M)\b", txt)
        if not m:
            continue
        try:
            d = datetime.datetime.strptime(m.group(1), "%Y%m%d").date()
        except ValueError:
            continue
        tm = ""
        if t:
            h = int(t.group(1)) % 12 + (12 if t.group(3) == "PM" else 0)
            tm = fmt_time(h, int(t.group(2)))
        if re.search(r"cancel", txt, re.I) or (d.month == 1 and d.day == 1):
            continue                                 # notices dated New Year's Day are the year's calendars
        out.append((d, tm, name, "", RI_OM + eid))
    return out


READERS = {"riom": read_riom, "agendacenter": read_agendacenter, "agendalist": read_agendalist, "ics": read_ics, "gcal": read_gcal, "apptegy": read_apptegy, "tribe": read_tribe, "jsonld": read_jsonld}


# ------------------------------------------------------------------ from events to the card's meetings and a pattern
def to_meetings(evs, kind, school):
    """The next three meetings: the governing body's first, then other public bodies' to fill."""
    import seat_deep as D
    seen, rows = set(), []
    for d, tm, title, place, link in sorted(evs, key=lambda e: (e[0], e[1])):
        if d < TODAY or d > TODAY + datetime.timedelta(days=AHEAD):
            continue
        g = is_meeting(title, kind, school)
        if not g or (d, title.lower()) in seen or (g == 2 and (d, 2) in seen):
            continue
        seen.add((d, title.lower())); seen.add((d, g))
        if not tm:
            mm = re.search(r"\b(\d{1,2})(?::(\d\d))?\s*([ap])\.?\s*m\b", title, re.I)
            if mm:
                h = int(mm.group(1)) % 12 + (12 if mm.group(3).lower() == "p" else 0)
                tm = fmt_time(h, int(mm.group(2) or 0))
                title = re.sub(r"[,\s-]*\b\d{1,2}(?::\d\d)?\s*[ap]\.?\s*m\.?", "", title, flags=re.I).strip(" ,-")
        title = re.sub(r"\s*[-–—|,]?\s*(?:[A-Z][a-z]{2,8}\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4})\s*$", "", title)
        title = re.sub(r"(?i)^\s*(?:public notice|notice|reminder|tentative|updated?|revised|rescheduled)\s*[:–—-]\s*", "", title)
        title = re.sub(r"(?i)\.(pdf|docx?)$|\b(agenda|packet)s?( and (agenda|packet)s?)?( for)?\b", "", title)
        tt = re.search(r"(?i)[\s(,–—-]*\(?\b(\d{1,2})(?::(\d\d))?\s*([ap])?\.?\s*m?\.?\)?\s*$", title)
        if tt and (tt.group(2) or tt.group(3)):          # "School Board Meeting 7:00", "Council Meeting 6:30p", "(6 pm)"
            if not tm:
                h = int(tt.group(1)) % 12 + (12 if (tt.group(3) or "p").lower() == "p" else 0)
                tm = fmt_time(h, int(tt.group(2) or 0))
            title = title[:tt.start()]
        title = re.sub(r"\s+", " ", title).strip(" ,–—-:")
        title = re.sub(r"^(?:Regular|Special|Public) Meetings?:\s*(?=.*\bmeeting\b)", "", title, flags=re.I)
        rows.append((g, [d.isoformat(), tm, title[:80], link] + ([place] if place else [])))
    gov = [r for g, r in rows if g == 2]
    pick = gov[:2] + [r for g, r in rows if r not in gov[:2]]
    pick = sorted(pick[:3]) if gov else []
    return D.tidy(pick, kind, school) if pick else []


def body_name(title, kind, school):
    """The body's own name from a meeting title: "1 - Wiscasset Selectboard" to "Wiscasset Selectboard"."""
    t = re.sub(r"(?i)^[\d\s.-]+|\b(regular|special|public|scheduled|monthly|meetings?|agendas?|minutes|sessions?|mtg)\b|[-–—:|,]+$", " ", title or "")
    t = re.sub(r"(?i)\.(docx?|pdf|html?)\b|\b(?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b\.?|\b\d+(st|nd|rd|th)?\b|"
               r"\b(mon|tues|wednes|thurs|fri|satur|sun)day\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -–—:|,.")
    good = re.fullmatch(r"(?:[A-Z][\w.'&-]*\s+){0,4}(?:council|common council|commission|commissioners(?: court)?|board of [a-z &]{3,30}|"
                        r"select ?board|selectmen|supervisors|trustees|aldermen|legislature|fiscal court|quorum court|county court|"
                        r"police jury|town board|village board|township board|county board|school board|school committee)", t, re.I)
    if len(t) < 4 or re.fullmatch(r"(?i)(the )?(board|council|boe|bot)", t) or not good or \
            not (SCHOOL_YES.search(t) if school else GOV_YES.search(t)) or re.search(r"(?i)\b(of|est|and)$|\b(city|town|village) of\b", t):
        return "Board of education" if school else {"County": "County commission", "Village": "Village board"}.get(kind, "Council")
    return t[0].upper() + t[1:80]


def to_rule(evs, kind, school):
    """The governing body's pattern from the last six months, in seat_legistar's rule form, under the body's own name."""
    import seat_legistar as L
    gov = [e for e in evs if e[0] <= TODAY and is_meeting(e[2], kind, school) == 2 and
           not re.search(r"special|work|study|retreat|hearing|emergency|joint|budget", e[2], re.I)]
    if len(gov) < 4:
        return None
    names = [body_name(e[2], kind, school) for e in gov]
    shown = max(set(names), key=names.count)
    rule = L.infer([(e[0].isoformat(), e[1].replace(".", "").upper(), "Council", e[3]) for e in gov], TODAY)
    if rule:
        rule[0] = shown
    return rule


def read(spec, kind, school, st):
    typ, ref = spec
    try:
        return READERS[typ](ref, st)
    except Exception:
        return []


# ------------------------------------------------------------------ finding the feeds on a government's own pages
GCAL = re.compile(r"calendar\.google\.com/calendar/(?:u/\d+/)?(?:embed|r|htmlembed|ical)[^\"'<>\s]*", re.I)
ICS = re.compile(r"""(?:href|src|data-[\w-]+)\s*=\s*["']((?:webcal|https?)://[^"'<>\s]+?(?:\.ics|[?&](?:ical|ics|format=ical)[^"'<>\s]*|/ical/[^"'<>\s]*|iCalendar\.aspx[^"'<>\s]*)|/[^"'<>\s]+?(?:\.ics|[?&](?:ical|ics)=?[^"'<>\s]*|iCalendar\.aspx[^"'<>\s]*))["']""", re.I)
CAL_LINK = re.compile(r"""<a\b[^>]*href=["']([^"'#]+)["'][^>]*>(.*?)</a>""", re.I | re.S)
CAL_TEXT = re.compile(r"\b(calendar|events|board meetings?|meeting (?:schedule|calendar|dates)|district calendar)\b", re.I)


def gcal_ids(body):
    ids = []
    for m in GCAL.finditer(html.unescape(body)):
        u = m.group(0)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
        for s in q.get("src", []):
            ids.append(s)
        for c in q.get("cid", []):
            try:
                import base64
                ids.append(base64.b64decode(c + "=" * (-len(c) % 4)).decode())
            except Exception:
                pass
        mm = re.search(r"/ical/([^/]+)/public", u)
        if mm:
            ids.append(urllib.parse.unquote(mm.group(1)))
    return [i for i in dict.fromkeys(ids) if re.fullmatch(r"[\w.+-]+@[\w.-]+", i) and not re.search(r"holiday|#contacts|addressbook", i)]


def feeds_in(body, page_url):
    out = []
    m = re.search(r"thrillshare-cmsv2\.services\.thrillshare\.com/api/v4/o/(\d+)/", body)
    if m:
        root = re.match(r"https?://[^/]+", page_url).group(0)
        out.append(["apptegy", f"{m.group(1)}|{root}"])
    for i in gcal_ids(body):
        out.append(["gcal", i])
    for mm in ICS.finditer(body):
        u = html.unescape(mm.group(1))
        if re.search(r"google\.com|outlook|addtocalendar|add-to-calendar|/event/\d|eventid=|event_id=|\bid=\d{5,}", u, re.I):
            continue                      # one event's "add to my calendar" link, not a feed
        out.append(["ics", urllib.parse.urljoin(page_url, u)])
    if re.search(r"tribe-events|tribe_events|/wp-json/tribe/", body):
        out.append(["tribe", re.match(r"https?://[^/]+", page_url).group(0)])
    if jsonld_events(body, page_url):
        out.append(["jsonld", page_url])
    return out


def calendar_pages(body, page_url, limit=2):
    host = urllib.parse.urlsplit(page_url).netloc
    out = []
    for href, txt in CAL_LINK.findall(body):
        t = re.sub(r"<[^>]+>|\s+", " ", txt).strip()
        if len(t) > 40 or not CAL_TEXT.search(t + " " + href.rsplit("/", 1)[-1]):
            continue
        u = urllib.parse.urljoin(page_url, html.unescape(href))
        if urllib.parse.urlsplit(u).netloc != host or re.search(r"\.(pdf|docx?|jpe?g|png)$|/event/|eventid", u, re.I):
            continue
        if u not in out and u.rstrip("/") != page_url.rstrip("/"):
            out.append(u)
        if len(out) >= limit:
            break
    return out


def discover(key, r):
    """[[type, ref], ...] for one record, best first, each checked to give a meeting of the governing body."""
    kind, school, st = r[0], key.split(":")[1][0] == "s", key.split(":")[0]
    pages = [u for u in dict.fromkeys([r[2], r[3], r[12]]) if u and u.startswith("http") and not re.search(r"\.pdf$", u, re.I)]
    found, seen_pages = [], set()
    queue = pages[:3]
    while queue and len(seen_pages) < 5:
        u = queue.pop(0)
        if u in seen_pages:
            continue
        seen_pages.add(u)
        final, body = _get(u, "text/html")
        if not body:
            continue
        for f in feeds_in(body, final or u):
            if f not in found:
                found.append(f)
        if len(seen_pages) <= 2:
            queue += [c for c in calendar_pages(body, final or u) if c not in seen_pages]
    good = []
    uniq, keys = [], set()
    for f in found:
        key = (f[0], f[1].split("|")[0])
        if key not in keys:
            keys.add(key); uniq.append(f)
    for f in uniq[:12]:
        evs = read(f, kind, school, st)
        hits = [e for e in evs if is_meeting(e[2], kind, school) == 2]
        if hits:
            good.append((len([e for e in hits if e[0] >= TODAY]), len(hits), f, evs))
    good.sort(key=lambda g: (-g[0], -g[1]))
    return [g[2] for g in good[:2]], [e for g in good[:2] for e in g[3]]


# ------------------------------------------------------------------ the passes
def records(data, need_meetings=True):
    today = TODAY.isoformat()
    for f in sorted(os.listdir(os.path.join(data, "seat"))):
        if not re.fullmatch(r"[A-Z]{2}\.json", f):
            continue
        for i, r in json.load(open(os.path.join(data, "seat", f)))["b"].items():
            r = (r + [""] * 15)[:15]
            if i[0] not in "pmcs" or not r[2]:
                continue
            real = any(m[0] >= today and not (len(m) > 5 and m[5]) for m in (r[10] or []))
            if need_meetings and real:
                continue
            yield f"{f[:2]}:{i}", r


_reg = None


def registered(data):
    """Governments whose feeds are already on file: the nightly read covers them."""
    global _reg
    if _reg is None:
        p = os.path.join(data, "seat", "feeds.json")
        _reg = set(json.load(open(p)).get("f", {})) if os.path.exists(p) else set()
    return _reg


def _row(key, r, feeds, evs):
    kind, school = r[0], key.split(":")[1][0] == "s"
    rule = to_rule(evs, kind, school)
    return {"k": key, "f": feeds, "mt": to_meetings(evs, kind, school), "rule": rule}


def run_discover(data, out, threads=24):
    done = set()
    if os.path.exists(out):
        done = {json.loads(l)["k"] for l in open(out) if l.strip()}
    jobs = [(k, r) for k, r in records(data) if k not in done and k not in registered(data)]
    if os.environ.get("SEAT_REVERSE"):           # a second worker from the other end
        jobs.reverse()
    print(len(jobs), "governments to look over", flush=True)

    def one(j):
        k, r = j
        try:
            feeds, evs = discover(k, r)
            return _row(k, r, feeds, evs)
        except Exception:
            return {"k": k, "f": [], "mt": [], "rule": None}
    with open(out, "a") as fo, ThreadPoolExecutor(threads) as ex:
        for n, row in enumerate(ex.map(one, jobs)):
            fo.write(json.dumps(row, default=str) + "\n")
            if n % 200 == 0:
                fo.flush(); print(n, flush=True)


VENDOR = re.compile(r"legistar|granicus|civicclerk|civicplus|AgendaCenter|boarddocs|boardbook|primegov|iqm2|civicweb|diligent|simbli|"
                    r"eboardsolutions|novusagenda|escribe|municode|swagit|destiny", re.I)


def probe(key, r):
    """The agenda lists: a CivicPlus Agenda Center at the site's root, and the agendas page's own dated documents."""
    kind, school, st = r[0], key.split(":")[1][0] == "s", key.split(":")[0]
    feeds, evs = [], []
    root = re.match(r"https?://[^/]+", r[3] if "AgendaCenter" in (r[3] or "") else r[2])
    tries = [["agendacenter", root.group(0)]] if root else []
    if r[3] and not VENDOR.search(r[3]) and not re.search(r"\.pdf$", r[3], re.I):
        tries.append(["agendalist", r[3]])
    for f in tries:
        e = read(f, kind, school, st)
        if any(is_meeting(x[2], kind, school) == 2 for x in e) and (to_rule(e, kind, school) or to_meetings(e, kind, school)):
            feeds.append(f); evs += e
            break
    return feeds, evs


def run_probe(data, out, threads=32):
    done = set()
    if os.path.exists(out):
        done = {json.loads(l)["k"] for l in open(out) if l.strip()}
    jobs = [(k, r) for k, r in records(data) if k not in done and k not in registered(data)]
    print(len(jobs), "agenda lists to probe", flush=True)

    def one(j):
        k, r = j
        try:
            feeds, evs = probe(k, r)
            return _row(k, r, feeds, evs)
        except Exception:
            return {"k": k, "f": [], "mt": [], "rule": None}
    with open(out, "a") as fo, ThreadPoolExecutor(threads) as ex:
        for n, row in enumerate(ex.map(one, jobs)):
            fo.write(json.dumps(row, default=str) + "\n")
            if n % 500 == 0:
                fo.flush(); print(n, flush=True)


def run_read(data, out, threads=16):
    reg = json.load(open(os.path.join(data, "seat", "feeds.json"))).get("f", {})
    recs = dict(records(data, need_meetings=False))
    jobs = [(k, recs[k], v) for k, v in reg.items() if k in recs]
    print(len(jobs), "feeds to read", flush=True)

    def one(j):
        k, r, feeds = j
        st, school = k.split(":")[0], k.split(":")[1][0] == "s"
        evs = [e for f in feeds for e in read(f, r[0], school, st)]
        return _row(k, r, feeds, evs)
    with open(out, "w") as fo, ThreadPoolExecutor(threads) as ex:
        for row in ex.map(one, jobs):
            fo.write(json.dumps(row, default=str) + "\n")
    try:                                             # Rhode Island's portal names new bodies as their meetings come up
        run_ri(data, out + ".ri")
        with open(out, "a") as fo, open(out + ".ri") as fi:
            fo.write(fi.read())
    except Exception as e:
        print("Rhode Island portal:", e)


def run_apply(data, paths):
    """Feeds into feeds.json; meetings onto records with none read for real ahead; patterns into legistar.json "h"."""
    fpath, lpath = os.path.join(data, "seat", "feeds.json"), os.path.join(data, "seat", "legistar.json")
    reg = json.load(open(fpath)) if os.path.exists(fpath) else {"f": {}}
    leg = json.load(open(lpath))
    hist = leg.setdefault("h", {})
    files, today = {}, TODAY.isoformat()
    nf = nm = nr = 0
    for p in paths:
        for l in open(p):
            o = json.loads(l)
            k = o["k"]
            if o.get("f"):
                reg["f"][k] = o["f"]; nf += 1
            if o.get("rule"):
                hist[k] = o["rule"]; nr += 1
            if not o.get("mt"):
                continue
            st, i = k.split(":", 1)
            if st not in files:
                files[st] = json.load(open(os.path.join(data, "seat", f"{st}.json")))
            r = files[st]["b"].get(i)
            if r is None:
                continue
            r = (r + [""] * 15)[:15]
            if any(m[0] >= today and not (len(m) > 5 and m[5]) for m in (r[10] or [])):
                own = {re.sub(r"^https?://", "", m[3] or "").split("/")[0] for m in o["mt"]}
                if not all(re.sub(r"^https?://", "", m[3] or "").split("/")[0] in own for m in r[10] if m[0] >= today):
                    continue          # meetings read from another service stand
            r[10] = o["mt"]; nm += 1
            while r and r[-1] in ("", None, []):
                r.pop()
            files[st]["b"][i] = r
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    open(fpath, "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")) + "\n")
    open(lpath, "w").write(json.dumps(leg, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{nf} feeds registered, {nm} governments given meetings, {nr} patterns")


LEGISTAR_PEOPLE = {"NY:p3651000": ("https://legistar.council.nyc.gov/People.aspx", "Council Member")}


def run_people(data):
    """Members from a Legistar People page, for councils whose Legistar API wants a token (New York City)."""
    files, n = {}, 0
    for key, (url, title) in LEGISTAR_PEOPLE.items():
        st, i = key.split(":")
        _, body = _get(url, "text/html")
        names = []
        for row in re.findall(r'<tr[^>]*class="rg(?:Alt)?Row"[^>]*>(.*?)</tr>', body, re.S):
            cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if cells and cells[0] and not re.search(r"vacan|\d", cells[0], re.I):
                names.append([cells[0], title])
        if not 5 <= len(names) <= 80:
            continue
        if st not in files:
            files[st] = json.load(open(os.path.join(data, "seat", f"{st}.json")))
        r = (files[st]["b"][i] + [""] * 15)[:15]
        r[14], r[12] = names, r[12] or url
        files[st]["b"][i] = r
        n += 1
    # Chicago: the City Clerk's eLMS API names every sitting alderperson by ward
    pp = []
    for skip in (0, 100, 200):
        _, body = _get(f"https://api.chicityclerkelms.chicago.gov/person?size=100&skip={skip}", "application/json")
        try:
            rows = json.loads(body).get("data", [])
        except Exception:
            rows = []
        for x in rows:
            w, nm = (x.get("ward") or "").strip(), re.sub(r"\s+", " ", x.get("displayName") or "").strip()
            if not x.get("isActive") or not nm or not (w.isdigit() or w == "Mayor"):
                continue
            last, _, first = nm.partition(", ")
            if re.fullmatch(r"(Jr|Sr|II|III)\.?, .*", first):
                sfx, _, first = first.partition(", "); last = f"{last} {sfx}"
            pp.append((0 if w == "Mayor" else int(w), [f"{first} {last}".strip(), "Mayor" if w == "Mayor" else f"Alderperson, Ward {int(w)}"]))
        if len(rows) < 100:
            break
    if 30 <= len(pp) <= 60:
        if "IL" not in files:
            files["IL"] = json.load(open(os.path.join(data, "seat", "IL.json")))
        r = (files["IL"]["b"]["p1714000"] + [""] * 15)[:15]
        r[14] = [x for _, x in sorted(pp)]
        r[12] = r[12] or "https://www.chicago.gov/city/en/about/wards.html"
        files["IL"]["b"]["p1714000"] = r
        n += 1
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} councils given members from their own registers (New York City's Legistar People page, Chicago's eLMS)")


def _ri_key(n):
    n = html.unescape(n).lower().replace("-", " ")
    n = re.sub(r"\b(town|city|council|regional|school|committee|district|elementary|public|schools?|of|the)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def run_ri(data, out):
    """Find the Rhode Island councils and school committees on the Open Meetings portal's list of upcoming meetings,
    register each as a feed, and read it. The portal lists only bodies with a meeting coming up, so this runs nightly."""
    p = os.path.join(data, "seat", "RI.json")
    if not os.path.exists(p):
        return
    b = json.load(open(p))["b"]
    towns = {_ri_key(r[1]): i for i, r in b.items() if i[0] in "pm" and r[0] in ("City", "Town")}
    schools = {_ri_key(r[1]): i for i, r in b.items() if i[0] == "s"}
    _, page = _get("https://opengov.sos.ri.gov/openmeetings", "text/html")
    seen = {}
    for eid, name in re.findall(r"EntityID=(\d+)&(?:amp;)?MeetingID=\d+'><span>([^<]+)</span>", page):
        name = html.unescape(name).strip()
        m = re.fullmatch(r"(.+?) (?:Town|City) Council", name)
        s = re.fullmatch(r"(.+?) (?:Regional )?School Committee", name)
        i = towns.get(_ri_key(m.group(1))) if m else schools.get(_ri_key(s.group(1))) if s else None
        if i and i not in seen:
            seen[i] = (eid, name)
    with open(out, "w") as fo:
        for i, (eid, name) in seen.items():
            r = b[i]
            kind, school = r[0], i[0] == "s"
            f = ["riom", f"{eid}|{name}"]
            evs = read_riom(f[1], "RI")
            fo.write(json.dumps(_row(f"RI:{i}", r, [f], evs), default=str) + "\n")
    print(f"{len(seen)} Rhode Island councils and school committees found on the Open Meetings portal")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "ri":
        run_ri(sys.argv[2], sys.argv[3])
    elif cmd == "discover":
        run_discover(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 24)
    elif cmd == "probe":
        run_probe(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 32)
    elif cmd == "read":
        run_read(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 16)
    elif cmd == "people":
        run_people(sys.argv[2])
    elif cmd == "apply":
        run_apply(sys.argv[2], sys.argv[3:])
