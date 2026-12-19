"""Take a Seat: the names of the people who sit on a government, read from its members page (December 19, 2026).

Dylan: officials may be named in the tool for information. A members page lists each member with a title (Mayor, Council
Member, Commissioner, Supervisor, Trustee, Alderman, Board Member), either on one line ("Mayor Jane Doe", "Jane Doe,
Council Member") or on neighbouring lines (a name, then "District 3 Commissioner"). A page counts only when it yields two
to fifteen people with a seat title; anything else is left to the members page link.

people(url) -> [[name, title], ...]
"""
import re, html
import seat_crawl as C

TITLE = (r"(?:Vice[- ]Mayor|Deputy Mayor|Mayor Pro[- ]Tem(?:pore)?|Mayor|Council ?(?:wo)?(?:member|man|person)|Council Member|"
         r"Councilor|Councillor|Alder(?:man|woman|person)?|(?:County |District |Chief )?Commissioner|Supervisor|Trustee|"
         r"Select ?(?:wo)?(?:man|person|board member)|Board Member|Freeholder|Legislator|"
         r"(?:Board |Council )?(?:Vice[- ])?(?:President|Chair(?:man|woman|person)?)|County Judge|Judge Executive|"
         r"Clerk|Treasurer|Secretary|Director|Member(?: at[- ]Large)?)")
NUMW = r"(?:\d{1,2}|(?i:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)|[A-H])"
LABEL = r"(?:At[- ]Large\s+)?(?:District|Ward|Precinct|Place|Position|Seat|Area|Zone)\s*#?\s*" + NUMW + r"(?:\s*,\s*" + TITLE + r")?"
BARE = re.compile(r"^" + LABEL + r"$", re.I)
SEAT = re.compile(r"^(?:(?:Ward|District|Precinct|Seat|Position|Place|Post|Area|Zone)\s*#?\s*\w+\s*[,:\-]?\s*)?" + TITLE +
                  r"(?:\s*[,:\-]?\s*(?:Ward|District|Precinct|Seat|Position|Place|Post|Area|Zone|At[- ]Large)\s*#?\s*\w*)?$", re.I)
U, L_ = "A-ZÀ-ÖØ-Þ", "a-zß-öø-ÿ"
NAME = (rf"(?:[{U}][{L_}]+(?:[{U}][{L_}]+)?|[{U}]\.)(?:[-'][{U}][{L_}]+)?(?:\s+(?:[{U}]\.|[{U}][{L_}]+(?:[-'][{U}][{L_}]+)?|[\"“][{U}][{L_}]+[\"”]))?"
        rf"\s+(?:(?:de|De|van|Van|von|del|Del|la|La|St\.|Mc|O')\s*)?[{U}][A-Za-zÀ-ÿ'\-]+(?:\s+(?:Jr\.?|Sr\.?|II|III|IV))?")
HONOR = re.compile(r"^(?:Dr|Mr|Mrs|Ms|Rev|Hon)\.?\s+")
NAME_RE = re.compile(r"^" + NAME + r"$")
STOP = set("""city county council board town village township borough parish district ward meeting meetings agenda agendas
minutes contact email phone fax office department hall commission commissions government services read more home about
click here view staff street avenue road suite drive court boulevard members member page news calendar events directory
committee committees public notice notices state united states america school schools education police fire park parks
budget elected officials official chamber center planning zoning appointed term terms election elections vacant vacancy
the and for of to our your welcome bio biography photo profile message mayor's question questions information map login
search menu skip main content facebook twitter instagram youtube linkedin employment jobs pay online apply
vice president chair chairman chairwoman chairperson secretary treasurer judge commissioner commissioners trustee trustees supervisor alderman position precinct seat
live stream streaming livestream financial report reports policies policy countywide citywide document documents
resource resources form forms video videos audio archive archives packet packets transparency records request requests portal watch
pro tem tempore university college examiner hearing former emeritus assistant deputy interim acting tax assessor collector recorder sheriff attorney auditor engineer manager administrator constable justice peace coroner surveyor""".split())
TRIM = re.compile(r"\s*(?:\(.*?\)|\|.*)$")


def lines_of(body):
    body = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header)[^>]*>.*?</\1>", " ", body)
    body = re.sub(r"(?i)<br\s*/?>|</?(?:p|div|li|h[1-6]|td|th|tr|dt|dd|span|strong|b|a|figcaption|section|article)[^>]*>", "\n", body)
    t = html.unescape(re.sub(r"<[^>]+>", " ", body)).replace("\xa0", " ")
    out = []
    for ln in t.split("\n"):
        ln = re.sub(r"\s+", " ", ln).strip(" \t-–—:|•·,")
        if ln:
            out.append(ln)
    return out


def is_seat(t):
    t = t.strip()
    return bool(SEAT.match(t) or BARE.match(t))


def good_name(s):
    s = HONOR.sub("", TRIM.sub("", s).strip(" ,"))
    if not NAME_RE.match(s) or len(s) > 40:
        return ""
    if any(w.lower().strip(".'\"") in STOP for w in s.split()):
        return ""
    return s


def tidy_title(t):
    t = re.sub(r"\s+", " ", t).strip(" ,:-")
    if t.isupper():
        t = " ".join(w.capitalize() for w in t.split())
    t = re.sub(r"#\s*(\d)", r"\1", t)
    t = re.sub(r"(?i)^council ?(wo)?(man|person|member)$", "Council member", t)
    return t[:1].upper() + t[1:]


def extract(lines):
    found, seen = [], set()

    def add(n, t):
        n = good_name(n)
        if n and n not in seen and is_seat(t):
            seen.add(n)
            found.append([n, tidy_title(t)])

    for k, ln in enumerate(lines):
        if len(ln) > 90:
            continue
        m = re.match(r"^(" + TITLE + r"(?:\s*(?:Ward|District|Seat|Position|Place|Post|Area|Zone)\s*#?\s*\w+)?|" + LABEL + r")\s*[,:\-–]?\s+(" + NAME + r")\s*$", ln)
        if m:
            add(m.group(2), m.group(1)); continue
        m = re.match(r"^((?:(?:Dr|Mr|Mrs|Ms|Rev|Hon)\.?\s+)?" + NAME + r")\s*[,:\-–|]\s*(.+)$", ln)
        if m and is_seat(m.group(2)):
            add(m.group(1), m.group(2)); continue
        if good_name(ln):
            for j in (k + 1, k - 1, k + 2):
                if 0 <= j < len(lines) and len(lines[j]) < 60 and is_seat(lines[j]):
                    add(ln, lines[j]); break
    return found


UNIQUE = re.compile(r"(?i)^(vice[- ])?(mayor|president|chair(man|woman|person)?|county judge|mayor pro tem(pore)?|board president|council president)$")


def clean(found):
    """One holder per single seat (a second Mayor on a page is a former one), and names that are not a title."""
    out, titles = [], set()
    for n, t in found:
        if not good_name(n):
            continue
        k = t.lower().replace("-", " ")
        if UNIQUE.match(t):
            if k in titles:
                continue
            titles.add(k)
        out.append([n, t])
    return out


def people(url):
    try:
        _, body, _ = C.get(url)
    except Exception:
        return []
    found = clean(extract(lines_of(body)))
    # a page that lists only staff (Clerk, Director, Secretary) is not a roster of the people who decide
    seats = [p for p in found if not re.match(r"(?i)^(clerk|treasurer|secretary|director)$", p[1])]
    return found[:15] if 2 <= len(seats) <= 15 and len(found) <= 20 else []
