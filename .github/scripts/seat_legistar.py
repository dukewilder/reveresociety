"""Take a Seat: next meetings from Legistar's public web API (webapi.legistar.com/v1/{client}/events), December 19, 2026.

Legistar runs the calendars of many of the largest cities and counties. Its servers turn away datacenter addresses, so
this reader is tried on the nightly job and records whether it got through (data/seat/legistar.json, "ok" and "failed"
counts) and is also fed events harvested in a person's browser (harvest()). Standard library only.
"""
import json, re, urllib.request, urllib.parse, datetime

UA = {"User-Agent": "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)",
      "Accept": "application/json"}
SKIP = re.compile(r"cancel|postpon|rescheduled|work ?session closed|executive session only", re.I)


def events_url(client, today=None, top=10):
    today = today or datetime.date.today().isoformat()
    q = {"$filter": f"EventDate ge datetime'{today}'", "$orderby": "EventDate asc,EventTime asc", "$top": str(top)}
    return f"https://webapi.legistar.com/v1/{client}/events?" + urllib.parse.urlencode(q, safe="$'")


def tidy_time(t):
    t = (t or "").strip().upper().replace(".", "")
    m = re.match(r"(\d{1,2})(?::(\d{2}))?\s*([AP])M?", t)
    if not m or (not m.group(2) and not re.match(r"\d{1,2}\s*[AP]M", t)):
        return ""
    h, mi, ap = int(m.group(1)), m.group(2) or "00", m.group(3)
    return f"{h}:{mi} {'a.m.' if ap == 'A' else 'p.m.'}" if mi != "00" else f"{h} {'a.m.' if ap == 'A' else 'p.m.'}"


def meetings(events, client):
    """Legistar event records to Take a Seat meetings: [date, time, body, link, location]."""
    out, seen = [], set()
    for e in events or []:
        name = (e.get("EventBodyName") or "").strip()
        if not name or SKIP.search(e.get("EventAgendaStatusName") or "") or SKIP.search(e.get("EventComment") or ""):
            continue
        d = (e.get("EventDate") or "")[:10]
        if not re.match(r"\d{4}-\d\d-\d\d", d):
            continue
        key = (d, name)
        if key in seen:
            continue
        seen.add(key)
        link = e.get("EventInSiteURL") or f"https://{client}.legistar.com/Calendar.aspx"
        loc = re.sub(r"\s+", " ", (e.get("EventLocation") or "")).strip()[:90]
        out.append([d, tidy_time(e.get("EventTime")), name, link] + ([loc] if loc else []))
    return out[:6]


def fetch(client, timeout=15):
    with urllib.request.urlopen(urllib.request.Request(events_url(client), headers=UA), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def client_of(url):
    m = re.search(r"https?://([a-z0-9-]+)\.legistar\.com", url or "", re.I)
    return m.group(1).lower() if m else ""


# ---------------------------------------------------------------- the regular pattern, for when the API is out of reach
# data/seat/legistar.json "r": client -> [body, kind, weekday, [nth], parity, time, place, [posted "YYYY-MM-DD time"]]
# (tools/seat_legistar_rules.py writes it from data_src/legistar_rules.txt). The nightly job projects the next dates
# from it, so a Legistar calendar the job can't read still shows when its governing body meets (December 19, 2026).
ANCHOR = datetime.date(2026, 5, 4)      # a Monday: biweekly parity counts weeks from here


def _nth(y, m, wd, n):
    import calendar
    days = [d for d in range(1, calendar.monthrange(y, m)[1] + 1) if datetime.date(y, m, d).weekday() == wd]
    if n == -1:
        return datetime.date(y, m, days[-1])
    return datetime.date(y, m, days[n - 1]) if n <= len(days) else None


def holidays(y):
    """Days a regular meeting is moved or skipped: the federal holidays (Columbus Day aside, since many governments meet)
    and Christmas Eve, the day after Thanksgiving, and New Year's Eve."""
    f = lambda m, wd, n: _nth(y, m, wd, n)
    th = f(11, 3, 4)
    return {datetime.date(y, 1, 1), f(1, 0, 3), f(2, 0, 3), f(5, 0, -1), datetime.date(y, 6, 19), datetime.date(y, 7, 4),
            f(9, 0, 1), datetime.date(y, 11, 11), th, th + datetime.timedelta(days=1), datetime.date(y, 12, 24),
            datetime.date(y, 12, 25), datetime.date(y, 12, 31)}


def project(rule, client, today=None, count=3, days=75, link=None, flag=2):
    """The next meetings from a rule: the ones already posted while any are ahead, then the pattern's dates (flag 2)."""
    today = today or datetime.date.today()
    body, kind, wd, ns, parity, tm, loc, posted = (rule + [""] * 8)[:8]
    link = link or f"https://{client}.legistar.com/Calendar.aspx"
    tail = [loc] if loc else []
    ahead = []
    for p in posted or []:
        d, _, t = p.partition(" ")
        if d >= today.isoformat():
            ahead.append([d, tidy_time(t), body, link] + tail)
    if ahead:
        return sorted(ahead)[:count]
    if kind not in ("monthly", "weekly", "biweekly"):
        return []
    out, end = [], today + datetime.timedelta(days=days)
    if kind == "monthly":
        y, m = today.year, today.month
        while len(out) < count and datetime.date(y, m, 1) <= end:
            for n in sorted(ns, key=lambda n: 9 if n == -1 else n):
                d = _nth(y, m, wd, n)
                late = len(ns) > 1 and d and d.month == 12 and d.day >= 22     # twice-monthly boards skip it
                if d and today <= d <= end and d not in holidays(d.year) and not late:
                    out.append(d)
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    else:
        for w in (wd if isinstance(wd, list) else [wd]):
            d = today + datetime.timedelta(days=(w - today.weekday()) % 7)
            while d <= end:
                winter = (d.month == 12 and d.day >= 21) or (d.month == 1 and d.day <= 3)   # the usual holiday recess
                if (kind == "weekly" or ((d - ANCHOR).days // 7) % 2 == parity) and d not in holidays(d.year) and not winter:
                    out.append(d)
                d += datetime.timedelta(days=7)
    return [[d.isoformat(), tidy_time(tm), body, link] + (tail or [""]) + [flag] for d in sorted(set(out))[:count]]


GOV = re.compile(r"(council|commission\b|commissioners|supervisors|aldermen|board of trustees|village board|town board|selectboard|"
                 r"board of education|school board|board of directors|county board|legislature|commissioners court|county court)", re.I)
EXC = re.compile(r"(committee|planning|zoning|study|work ?session|workshop|authority|advisory|appeals|adjustment|redevelop|housing|"
                 r"historic|park|library|personnel|budget|retreat|joint|special|hearing|agenda review|briefing|tax|airport|transit|"
                 r"utilit|youth|arts|human|ethics|pension|retire|civil service|city service|design|landmark|police|fire|water|sewer|port|cra\b|"
                 r"community dev|economic|canvass|town hall|board of review|equalization|executive session|closed session)", re.I)


STRONG = re.compile(r"board of (supervisors|legislators|commissioners|county commissioners|aldermen|education|trustees|selectmen)|"
                    r"county board|city council|common council|county council|commissioners'? court|legislature|town council|"
                    r"village board|school board|select ?board|fiscal court|quorum court|county commission", re.I)


def infer(events, today=None, days=200):
    """The regular pattern of a government's main body from its past meetings, as the December 19 harvest worked it out
    in the browser: events [(YYYY-MM-DD, time, body, place)] from the last six months or so. Returns a rule for project()
    or None when no weekly, every-other-week, or nth-weekday pattern covers half its meetings."""
    today = today or datetime.date.today()
    start = today - datetime.timedelta(days=days)
    cnt = {}
    for d, t, b, _ in events:
        b = (b or "").strip()
        if GOV.search(b) and not EXC.search(b) and start.isoformat() <= d <= today.isoformat():
            cnt[b] = cnt.get(b, 0) + 1
    score = lambda n: cnt[n] + (15 if re.search("regular", n, re.I) else 0) + (25 if STRONG.search(n) else 0)
    names = sorted((n for n in cnt if cnt[n] >= 4), key=score, reverse=True)
    if not names:
        return infer(events, today, {200: 120, 120: 70}[days]) if days in (200, 120) else None
    body = names[0]
    mine = [e for e in events if (e[2] or "").strip() == body]
    past = sorted({datetime.date.fromisoformat(e[0]) for e in mine if start.isoformat() <= e[0] <= today.isoformat()})
    months, m = [], (start.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
    while m + datetime.timedelta(days=27) < today.replace(day=1):
        months.append((m.year, m.month)); m = (m + datetime.timedelta(days=32)).replace(day=1)
    anchor = start + datetime.timedelta(days=(7 - start.weekday()) % 7)
    nweeks = max(1, (today - anchor).days // 7)
    best = None
    for wd in range(7):
        on = [d for d in past if d.weekday() == wd]
        if len(on) < 4:
            continue
        weeks = {(d - anchor).days // 7 for d in on}
        cands = []
        if len(weeks) / nweeks >= 0.75:
            cands.append(("weekly", None, 0, len(weeks) / nweeks * len(on) / len(past) * 1.05))
        for p in (0, 1):
            hit = len([k for k in weeks if k % 2 == p]) / max(1, (nweeks + 1) // 2)
            other = len([k for k in weeks if k % 2 != p]) / max(1, nweeks // 2)
            if hit >= 0.75 and other <= 0.25:
                cov = len([d for d in on if ((d - anchor).days // 7) % 2 == p]) / len(past)
                cands.append(("biweekly", None, p, hit * cov))
        ns = []
        for n in (1, 2, 3, 4, -1):
            got = sum(1 for (y, mo) in months if any(d.year == y and d.month == mo and
                      (_nth(y, mo, wd, n) == d) for d in on))
            if len(months) >= 2 and got / len(months) >= 0.57:
                ns.append(n)
        if 4 in ns and -1 in ns:
            ns.remove(-1)
        if ns:
            cov = len([d for d in on if any(_nth(d.year, d.month, wd, n) == d for n in ns)]) / len(past)
            cands.append(("monthly", ns, 0, cov))
        for kind, n_, par, sc in cands:
            if not best or sc > best[4]:
                best = (kind, wd, n_, par, sc)
    wk = [wd for wd in range(7) if len({(d - anchor).days // 7 for d in past if d.weekday() == wd}) / nweeks >= 0.7]
    if len(wk) > 1:
        cov = len([d for d in past if d.weekday() in wk]) / len(past)
        if cov > (best[4] if best else 0) and cov >= 0.6:
            best = ("weekly", wk, None, 0, cov)
    if not best or best[4] < 0.5:     # a summer recess can sink six months: try the last four, then the last two
        return infer(events, today, {200: 120, 120: 70}[days]) if days in (200, 120) else None
    kind, wd, ns, par, _ = best
    if kind == "biweekly":                       # project() counts weeks from ANCHOR
        par = (par + (anchor - ANCHOR).days // 7) % 2
    wds = wd if isinstance(wd, list) else [wd]
    sel = [e for e in mine if e[0] >= start.isoformat() and datetime.date.fromisoformat(e[0]).weekday() in wds][-12:]
    mode = lambda xs: max(set(xs), key=xs.count) if xs else ""
    return [body, kind, wd, ns or [], par, mode([e[1] for e in sel if e[1]]), mode([e[3] for e in sel if e[3]]), []]
