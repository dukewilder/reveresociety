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
    m = re.match(r"(\d{1,2}):(\d{2})\s*([AP])M?", t)
    if not m:
        return ""
    h, mi, ap = int(m.group(1)), m.group(2), m.group(3)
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
