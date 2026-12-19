"""BoardDocs meetings: the posted meetings ahead from a board's public meetings list, or, when none is posted, the board's
regular pattern worked out from its past meetings (flag 2). Used by bd_read.py on dukewilder each night.
meetings(base) -> rows [date, time, name, link, flag?]; base is https://go.boarddocs.com/<st>/<org>/Board.nsf"""
import json, re, datetime, urllib.request
import seat_legistar as L

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
LINK = re.compile(r"https?://(?:go\.|www\.)?boarddocs\.com/([a-z]{2,3})/([\w-]+)/Board\.nsf", re.I)
TIME = re.compile(r"\b(\d{1,2})(?::(\d\d))?\s*([ap])\.?\s*m\b\.?", re.I)
DATE = re.compile(r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(st|nd|rd|th)?,?\s*(\d{4})?|"
                  r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b|\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday),?")
MEET = re.compile(r"(?i)meeting|session|hearing|workshop|retreat|board")
GOVN = re.compile(r"(?i)regular|board meeting|business meeting|board of (education|trustees|directors)|school board|^meeting$|"
                  r"^board$|monthly meeting|public meeting")
NOTGOV = re.compile(r"(?i)work|study|special|closed|executive|retreat|workshop|committee|hearing|training|organi[sz]ational|"
                    r"budget|emergency|joint|policy|finance|facilit|audit|student|recogni|celebrat|reorgani|canvass|town hall")


def base_of(url):
    m = LINK.search(url or "")
    return f"https://go.boarddocs.com/{m.group(1).lower()}/{m.group(2)}/Board.nsf" if m else ""


def clock(text):
    m = TIME.search(text or "")
    if not m:
        return ""
    h, mi = int(m.group(1)), m.group(2) or "00"
    return f"{h}:{mi} {m.group(3).upper()}M" if 1 <= h <= 12 else ""


def clean(name):
    """THE SCHOOL BOARD OF ST. LUCIE COUNTY - REGULAR MEETING - DECEMBER 8, 2026 - 5:30 P.M. -> Regular meeting"""
    n = TIME.sub(" ", DATE.sub(" ", name or ""))
    parts = [p.strip(" -–,:|@()") for p in re.split(r"\s+[-–|:]\s+|\s*[|]\s*", n)]
    parts = [p for p in parts if p and re.search(r"[a-z]", p, re.I)]
    pick = next((p for p in parts if MEET.search(p) and not re.match(r"(?i)the\s+(school\s+)?board\s+of\b", p)),
                parts[-1] if parts else "")
    pick = re.sub(r"\s+", " ", pick).strip()
    if pick.isupper() or pick.islower():
        pick = pick.capitalize()
    return pick[:80]


def meetings(base, today=None):
    today = today or datetime.date.today()
    req = urllib.request.Request(base + "/BD-GETMeetingsListForSEO?open", data=b"current_committee_id=",
                                 headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded",
                                          "X-Requested-With": "XMLHttpRequest", "Referer": base + "/Public"})
    ev = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace"))
    up, hist = [], []
    for e in ev:
        d = (e.get("Date") or "")[:10]
        raw = re.sub(r"\s+", " ", e.get("Name") or "").strip()
        desc = re.sub(r"\s+", " ", e.get("Description") or "")
        if not re.match(r"\d{4}-\d\d-\d\d", d) or re.search(r"(?i)cancel|postpon|resched", raw):
            continue
        name, t = clean(raw) or "Board meeting", clock(raw) or clock(desc[:200])
        if today.isoformat() <= d <= (today + datetime.timedelta(days=120)).isoformat():
            up.append([d, L.tidy_time(t) if t else "", name, base + "/Public"])
        elif d < today.isoformat() and GOVN.search(name) and not NOTGOV.search(name):
            hist.append((d, t, "School Board", ""))
    if up:
        return sorted(up)[:3]
    rule = L.infer(hist, today)
    if rule:
        rule[0] = "Regular meeting"
        return L.project(rule, "", today, link=base + "/Public", flag=2)
    return []
