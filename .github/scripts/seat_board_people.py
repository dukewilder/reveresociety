"""Take a Seat: who sits on the board, read from the government's own board page (December 20, 2026).

For governments with a website and no roster, this follows the home page's link to its board page ("Board of
Education", "School Board", "City Council", "Board of Commissioners" ...), and reads the members off that page: a
person's name (first name on the Census Bureau's list of first names) beside a board title (President, Vice President,
Trustee, Member, Commissioner, Council Member, District 3, Position 2 ...). Staff (superintendents, clerks to the board,
assistants) are left out. A page gives a roster only when three to thirty people read that way and most carry a title.
Every request goes out as RevereSocietyBot, and a site that refuses it is left alone.

Run: python3 seat_board_people.py read <data dir> <out.jsonl> [threads] [kinds: s,p,t,c]     then
     python3 seat_board_people.py apply <data dir> <in.jsonl>
"""
import html, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_crawl as C

FIRST = {l.strip() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "first_names.txt")) if l.strip() and not l.startswith("#")}
LINK = re.compile(r"^(the )?(board of (education|trustees|directors|supervisors|commissioners|county commissioners|selectmen|aldermen|"
                  r"legislators)|school board|school committee|board members?|meet (the|our|your) (board|council|commissioners|trustees)|"
                  r"our board|governing board|trustees|city council|town council|village board|county council|county commission|"
                  r"commissioners'? court|council ?members|mayor (and|&) (city |town )?council|select ?board|board of selectmen|"
                  r"elected officials|commissioners|council)$", re.I)
ROLE = re.compile(r"\b(president|vice[- ]?president|chair(man|woman|person)?|vice[- ]?chair(man|woman|person)?|trustee|board member|member|"
                  r"treasurer|secretary|clerk|commissioner|supervisor|council ?(wo)?man|council ?member|councilor|councillor|"
                  r"alder(man|woman|person)|selectman|selectwoman|select board|legislator|mayor|county judge|county executive|"
                  r"director|at[- ]large|district \w{1,4}|ward \w{1,3}|precinct \w{1,3}|position \w{1,3}|seat \w{1,3}|"
                  r"area \w{1,3}|zone \w{1,3}|subdistrict \w{1,3}|pro tem)\b", re.I)
STAFF = re.compile(r"superintendent|principal|assistant|coordinator|specialist|manager|administrat|counsel|attorney|"
                   r"executive director|director of|clerk to|secretary to|recording|student (board )?member|student rep|"
                   r"teacher|staff|department|office|business official|cfo|finance|hr\b|human resources|technology|"
                   r"liaison|consultant|deputy|city clerk|town clerk|village clerk|county clerk|treasurer'?s office", re.I)
STOP = set("""board county city town village council district commission school schools education public meeting meetings
agenda minutes contact about home news office department services government calendar elected officials members member
staff map view read more learn the of and for to in our your my at by with welcome message from page click here search
menu skip main content email phone fax address location hours directions submit request report pay apply online jobs
careers policy policies budget video live watch biography bio photo meet center hall street avenue road suite north south
administration admin superintendent office factsheet faq bucks stars canyon hills hill ridge academy park valley lake creek
heights springs grove woods meadow meadows point harbor garden gardens mountain view vista crossing ranch elementary middle
high intermediate primary preschool campus library stadium field gym""".split()) | set("""
east west president vice chair trustee trustees mission vision values strategic plan concert concerts choir band break
day days night week weekend holiday holidays recess graduation game games event events conference conferences break
festival fair camp program programs registration enrollment lunch menu menus sports athletics season spring summer fall
autumn winter dance parade show assembly ceremony banquet celebration tournament practice meet""".split())
NAME = re.compile(r"^(?:(?:Dr|Hon|Mr|Mrs|Ms|Rev)\.?\s+)?([A-Z][a-zA-Z'’\-]+)(?:\s+(?:[A-Z]\.|[A-Z][a-zA-Z'’\-]+|de|la|van|von|del|da|dos|"
                  r"du|di|St\.|Mc[A-Z]\w+)){1,3}(?:,?\s+(?:Jr|Sr|II|III|IV)\.?)?$")


def is_name(s):
    if not (5 <= len(s) <= 40):
        return False
    m = NAME.match(s)
    if not m or m.group(1).lower() not in FIRST:
        return False
    return not any(w.lower().strip(".,'’") in STOP for w in s.split()[1:])


def tidy(pp, default="Member"):
    """Names as people write them, titles without term years, one line per person."""
    out, keys = [], set()
    for n, t in pp:
        toks = n.split()
        if n.isupper():
            n = " ".join(w if re.fullmatch(r"(II|III|IV|JR\.?|SR\.?)", w) else w.capitalize() for w in toks).replace("Jr.", "Jr.").replace("JR", "Jr")
        elif any(re.fullmatch(r"[A-Z]{2,}", w) and w not in ("II", "III", "IV") for w in toks):
            continue                                     # "SUN Bucks", "Damon ISD": a program or an office, not a person
        if any(w.lower().strip(".,") in STOP for w in toks[1:]):
            continue                                     # "Bonita Canyon", "Loma Ridge": schools and places
        t = re.sub(r"^(title|position|role)\s*:\s*", "", t, flags=re.I)
        t = re.sub(r"[\s,–—-]*(\(?(19|20)\d{2}(\s*[–-]\s*(19|20)\d{2})?\)?\**)+$", "", t).strip(" ,(–—-*")
        t = t.title() if t.isupper() else t
        key = frozenset(w.lower().strip(".,") for w in n.split() if not re.fullmatch(r"(?i)(jr|sr|ii|iii|iv)\.?", w))
        if key in keys:
            continue
        keys.add(key)
        out.append([n, t or default])
    return out


def lines(body):
    b = re.sub(r"(?is)<(script|style|noscript|svg|head|nav|footer|header)\b.*?</\1>", " ", body)
    b = re.sub(r"(?i)<\s*(br|/?(div|p|li|h[1-6]|td|th|tr|section|article|span|strong|b|a|figcaption|dt|dd|label|button|em|i))\b[^>]*>", "\n", b)
    b = html.unescape(re.sub(r"<[^>]+>", " ", b))
    return [x for x in (re.sub(r"\s+", " ", y).strip(" |:-–—•·,;") for y in b.split("\n")) if x]


HON = re.compile(r"^(?:Dr|Hon|Mr|Mrs|Ms|Rev|Honorable)\.?\s+")
JUNK = re.compile(r"\b(you|may|contact|please|click|email|phone|elected in|term|serves|since|years?)\b", re.I)
HEADING = re.compile(r"board of (education|trustees|directors)|school (board|committee)|board members|governing board|"
                     r"meet (the|our) board|city council|town council|village board|council members|board of (supervisors|commissioners|selectmen)",
                     re.I)


def title_ok(t):
    if len(t) > 70 or not ROLE.search(t) or STAFF.search(t) or JUNK.search(t):
        return False
    return not any(is_name(x) for x in re.split(r"\s*[,|–—-]\s*", t))


def roster(body):
    L = lines(body)
    out, seen, staff = [], set(), 0
    for i, s in enumerate(L):
        cand, title = None, ""
        m = re.match(r"^(.{5,40}?)\s*(?:,|\||–|—|-|:)\s*(.{3,70})$", s)
        m2 = re.match(r"^((?:Board |School Board |Council |Vice[- ])?(?:President|Vice[- ]?President|Chair(?:man|woman|person)?|Trustee|"
                      r"Member|Treasurer|Secretary|Clerk|Commissioner|Supervisor|Council ?(?:wo)?man|Council ?member|Councilor|"
                      r"Alder(?:man|woman|person)?|Selectman|Mayor|Director)(?:,?\s+(?:District|Ward|Precinct|Position|Seat|Area|Zone)"
                      r"\s+\w{1,4})?)\s*[:,–—-]?\s+(.{5,40})$", s)
        if is_name(s):
            cand = s
            for j in (i + 1, i - 1):
                if 0 <= j < len(L) and not is_name(L[j]):
                    if STAFF.search(L[j]):
                        title = "staff"; break
                    if title_ok(L[j]):
                        title = L[j]; break
        elif m and is_name(m.group(1)):
            cand, title = m.group(1), ("staff" if STAFF.search(m.group(2)) else m.group(2) if title_ok(m.group(2)) else "")
        elif m2 and is_name(m2.group(2)):
            cand, title = m2.group(2), m2.group(1)
        if not cand:
            continue
        if title == "staff":
            staff += 1
            continue
        k = cand.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append([cand, title])
    fixed, keys = [], set()
    for n, t in out:                                     # "Jose Ramirez" + "III - Board Member"
        m = re.match(r"^(Jr|Sr|III|II|IV)\.?\s*[,–—-]?\s*(.*)$", t)
        if m:
            n, t = f"{n} {m.group(1)}{'.' if m.group(1) in ('Jr', 'Sr') else ''}", m.group(2)
        n = HON.sub("", n)
        t = re.sub(r"^(casual|elected|appointed)\s*[-–—:]\s*", "", t, flags=re.I)
        w = re.sub(r",?\s+(jr|sr|ii|iii|iv)\.?$", "", n.lower()).split()
        key = (w[0], w[-1])                              # "Melinda Barrett" and "Melinda E. Barrett" are one person
        if key in keys:
            continue
        keys.add(key)
        fixed.append([n, re.sub(r"\s+", " ", t)[:60]])
    fixed = tidy(fixed, default="")
    titled = [x for x in fixed if x[1]]
    if len(titled) >= 3 and len(titled) * 10 >= len(fixed) * 7 and staff <= len(titled):
        return titled
    head = " ".join(re.findall(r"(?is)<(?:title|h1|h2)[^>]*>(.*?)</(?:title|h1|h2)>", body)[:6])
    near_school = any(re.search(r"\b(elementary|middle|high|school|academy|campus)\b", L[j], re.I)
                      for i, x in enumerate(L) if is_name(x) for j in (i - 1, i + 1) if 0 <= j < len(L))
    if not titled and 3 <= len(fixed) <= 11 and not staff and not near_school and \
            HEADING.search(html.unescape(re.sub(r"<[^>]+>", " ", head))):
        return [[n, "Member"] for n, _ in fixed]       # a board page that lists its members by name alone
    return []


def links(final, body):
    out = []
    for href, txt in re.findall(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', body, re.S | re.I):
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", txt)).strip()
        if t and LINK.match(t):
            u = urljoin(final, html.unescape(href))
            if u.startswith("http") and u not in out and not re.search(r"\.(pdf|docx?|xlsx?|jpe?g|png)$", u, re.I):
                out.append(u)
    return out


def get(u):
    try:
        final, body, _ = C.get(u)
        return final or u, body or ""
    except Exception:
        return u, ""


def one(job):
    k, r = job
    school = k.split(":")[1][0] == "s"
    hi = 15 if school else 30
    queue = [u for u in [r[12]] if u]
    final, body = get(r[2])
    if body:
        queue += links(final, body)
    tried, best = [], ("", [])
    for u in queue:
        if len(tried) >= 4:
            break
        if u in tried:
            continue
        tried.append(u)
        f, b = get(u)
        if not b:
            continue
        ro = roster(b)
        if 3 <= len(ro) <= hi and len(ro) > len(best[1]):
            best = (f, ro)
        if not best[1] and len(tried) <= 2:
            queue += [v for v in links(f, b)[:3] if v not in queue]
    return {"k": k, "src": best[0], "pp": best[1]} if best[1] else None


def run_read(data, out, threads=24, kinds="s"):
    jobs = []
    for f in sorted(os.listdir(os.path.join(data, "seat"))):
        if re.fullmatch(r"[A-Z]{2}\.json", f):
            for i, r in json.load(open(os.path.join(data, "seat", f)))["b"].items():
                r = (r + [""] * 15)
                if i[0] in kinds and r[2] and not r[14]:
                    jobs.append((f"{f[:2]}:{i}", r))
    print(len(jobs), "governments with a site and no roster", flush=True)
    with open(out, "w") as fo, ThreadPoolExecutor(threads) as ex:
        for n, row in enumerate(ex.map(one, jobs)):
            if row:
                fo.write(json.dumps(row, ensure_ascii=False) + "\n"); fo.flush()
            if n % 500 == 0:
                print(n, flush=True)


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
        r = (r + [""] * 15)[:max(15, len(r))]
        if not r[14] or r[12] == o["src"]:
            r[14], r[12] = o["pp"], o["src"]
            n += 1
        while r and r[-1] in ("", None, []):
            r.pop()
        files[st]["b"][i] = r
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} rosters read from boards' own pages")


if __name__ == "__main__":
    if sys.argv[1] == "read":
        run_read(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 24, sys.argv[5] if len(sys.argv) > 5 else "s")
    else:
        run_apply(sys.argv[2], sys.argv[3])
