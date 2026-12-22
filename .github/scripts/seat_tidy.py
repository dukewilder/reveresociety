"""Take a Seat: clean the names on every roster (December 22, 2026). Run over data/seat after any reader and before seat_overrides.py.

The readers take names off thousands of differently built pages, and about one row in a hundred came out wrong: a title read as a
name ("Vice President"), a page's own words ("Meet Natalya", "Related Pages"), a person listed twice with the names turned round, a
title left on the name ("Councilwoman Erica Tolson"), or a police chief on the council's list. Each rule here is one of those.

  python3 seat_tidy.py <data dir> [--show]     --show prints every change and writes nothing
"""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = {w.strip().lower() for w in open(os.path.join(HERE, "first_names.txt")) if w.strip()}
_NOT = [w.strip().lower() for w in open(os.path.join(HERE, "not_names.txt"), encoding="utf-8") if w.strip() and w[0] != "#"]
NOT_WORD, NOT_NAME = {w for w in _NOT if " " not in w}, {w for w in _NOT if " " in w}      # "Solid Waste", "Area Maps", "Visit Website"
SUFFIX = re.compile(r"^(?:jr|sr|ii|iii|iv|v|esq|md|do|dds|dmd|dvm|phd|edd|rn|cpa|pe|mba|jd|od|dc|dpm|psyd|mpa)\b", re.I)
ROLE = (r"(?:Mayor Pro[- ]?Tem(?:pore)?|Mayor Protempore|Vice[- ]Mayor|Deputy Mayor|Mayor|Council ?(?:wo)?(?:man|member|person)|Council Member|Councill?or|"
        r"Alder(?:wo)?(?:man|person)?|Commissioner|Vice[- ]Chair(?:man|woman|person)?|Chair(?:man|woman|person)?|Vice[- ]President|President|Trustee|"
        r"Supervisor|Director|Clerk|Treasurer|Secretary|Board Member|Judge|Roadmaster|Non[- ]Working)")
LEAD = re.compile(rf"^(?:{ROLE}[,:]?\s+)+", re.I)
TAIL = re.compile(rf"(?:[,\s-]+{ROLE})+$", re.I)
RANK = re.compile(r"mayor|president|chair|supervisor|executive", re.I)
SEAT = re.compile(r",\s*((?:District|Ward|Precinct|Place|Position|Seat|Area|Zone)\s*#?\s*\w+)$", re.I)
# words that never stand in a person's name on their own
JUNK = set("""vice president presidents mayor pro tem tempore protempore council councilman councilwoman councilmember member members board chair chairman
chairwoman chairperson director directors clerk treasurer secretary commissioner commissioners trustee trustees supervisor supervisors district districts ward
place position seat precinct zone area at-large at large of the and to for city county town township village borough parish school schools public education
related pages page emergency management contact us info information email phone office offices staff news home about services service department departments
agenda agendas minutes meeting meetings calendar hall vacant vacancy open term expires deputy dupty assistant superintendent manager administrator police fire
chief law attorney finance planning zoning building one two three four five six seven eight nine ten i ii iii iv v vi vii viii ix x student representative rep
liaison legal counsel committee committees policy policies links quick menu search facebook twitter instagram login sign in read more view learn click here""".split())
STAFF = re.compile(r"\b(?:police(?! jur)|sheriff|fire|chief|city manager|town manager|village manager|county manager|manager|administrator|attorney|solicitor|engineer|"
                   r"assistant|coordinator|inspector|librarian|superintendent|public works|planner|finance|building|zoning|assessor|coroner|auditor|law director|"
                   r"capt(?:ain)?|lieutenant|sergeant|parks|recreation|utilities|human resources|payroll|receptionist|deputy (?:city|county|town|village|clerk|director))\b", re.I)
ELECTED = re.compile(r"council|commission|trustee|alder|mayor|select|board|president|supervisor|magistrate|juror|chair|judge|executive|member|"
                     r"(?:ward|district|place|position|seat|precinct|at[- ]large)", re.I)


def words(n):
    return re.sub(r"[^\w' -]", " ", n.lower()).split()


def tidy(i, pp, st=""):
    """i is the record id: c county, p city or village, m town or township, s school district."""
    out, seen, staff = [], {}, 0
    for row in pp:
        n, t = str(row[0]).strip(" ,;:-"), str(row[1] if len(row) > 1 else "").strip()
        m = SEAT.search(n)
        if m:
            n = n[:m.start()]
            t = t if re.search(re.escape(m.group(1)), t, re.I) else (f"{t}, {m.group(1)}" if t else m.group(1))
        n = re.sub(r"^Meet\s+(?=\S+\s+\S+)", "", n)
        n = re.sub(r"\s*(?:-\s*Elected|\bHeadshot)$|^Call\s+(?=\S+\s+\S+)", "", n)
        if re.match(r"(?:Senator|Representative|State (?:Senator|Representative))\s", n):       # the state legislator's box on a town page
            continue
        if i[0] in "pm" and re.search(r"\bcounty (?:legislator|commissioner|executive|judge|supervisor|clerk|council)", t, re.I):      # the county's box on a town page
            continue
        m = re.search(r"\s*\((?:(?:[A-Z]|Dist(?:rict|\.)?)[- ]\s?(\d+))\)$", n)                       # "Tammy Hawkins (D-1)", "Bob Fisher (Dist. 6)"
        if m:
            n = n[:m.start()]
            t = t if re.search(r"district", t, re.I) else f"{t}, District {m.group(1)}" if t else f"District {m.group(1)}"
        n = re.sub(r"^/\s*|\s*/\s*(?:Vice|Member|Chair\w*|Secretary|Treasurer)?$|\s+(?:President|Secretary)/(?:Chairperson|Treasurer)$", "", n)
        if "," in n:
            a, b = [x.strip() for x in n.split(",", 1)]
            if not SUFFIX.match(b.replace(".", "")):
                if re.search(r"\s\w$", a):                                            # "James R, Martin"
                    n = a + " " + b
                elif " " in a:                                                        # "Sara Innamorato, County Executive"
                    b = re.sub(r"\bCouncil (?=District|At[- ]Large)|\s*\([A-Z]\)$", "", b, flags=re.I)
                    b = re.sub(r"\bVice-Pres\b|^V\.? ?P\.?$", "Vice President", b, flags=re.I).strip()
                    if re.search(r"executive", b, re.I) or (re.search(r"president|chair|district|ward|at[- ]large", b, re.I) and not RANK.search(t)):
                        t = b
                    n = a
                elif b.split()[0].lower() in FIRST or len(b.split()) == 1:                # "Shields, Hillary"
                    n = b + " " + a
        if " " not in n:
            n = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n)                                # "JimWertz"
        if n.isupper() and len(n) > 6:                                                # "THOMAS E DONAHOO"
            n = re.sub(r"\b(Mc)([a-z])", lambda x: x.group(1) + x.group(2).upper(), n.title())
            n = re.sub(r"\b(Ii|Iii|Iv)\b", lambda x: x.group(0).upper(), n)
        n = re.sub(rf"(?<=\w)\s*[-,]\s*({ROLE})\s*(?:&|and|/).*$", r", \1", n, flags=re.I)      # "Dave Garland- Vice Chairman & Roadmaster"
        for pat in (LEAD, TAIL):
            g = pat.search(n)
            rest = (n[g.end():] if pat is LEAD else n[:g.start()]).strip() if g else ""
            if g and len(rest.split()) >= 2:
                role = g.group(0).strip(" ,:-")
                if re.fullmatch(r"(?:board |council ?)?member|", t, re.I):
                    t = role
                n = rest
        w = words(n)
        # a name needs two words, and one of them has to be more than a title or a page's own word
        if len(w) < 2 or all(x in JUNK or x.isdigit() for x in w) or re.search(r"\b(?:at[- ]large|vacan\w*|related pages|management)\b", n, re.I) or w[0] == "meet":
            continue
        if " ".join(w) in NOT_NAME or n.lower() in NOT_NAME or n.lower() in NOT_WORD or any(x in NOT_WORD for x in w):
            continue
        if sum(x in JUNK for x in w) >= len(w) - 1 and LEAD.match(n + " "):      # "Mayor Ochoa", "Council Member Pullen"
            continue
        if i[0] != "s" and STAFF.search(t) and not ELECTED.search(t):
            staff += 1
            continue
        k = frozenset(x for x in w if x not in ("jr", "sr", "ii", "iii"))
        if k in seen:                                                             # the same person with the names turned round
            j = seen[k]
            if out[j][0].split()[0].lower() not in FIRST and n.split()[0].lower() in FIRST:
                out[j] = [n, out[j][1]] + list(row[2:])
            if RANK.search(t) and not RANK.search(out[j][1]):                         # keep the title that says more
                out[j][1] = t
            continue
        seen[k] = len(out)
        out.append([n, t] + list(row[2:]))
    if staff and staff >= len(out):                                               # a staff directory, not a council
        return []
    if len(pp) > 1 and len(out) == 1 and not re.search(r"mayor|president|supervisor|chair|executive|judge", out[0][1], re.I):
        return []                                                                 # one leftover says nothing about the board
    return out


def main(data, show=False):
    a = b = c = 0
    for f in sorted(glob.glob(os.path.join(data, "seat", "[A-Z][A-Z].json"))):
        d = json.load(open(f)); hit = False
        for i, r in d["b"].items():
            if len(r) < 15 or not r[14]:
                continue
            new = tidy(i, r[14], f[-7:-5])
            if new != r[14]:
                a += 1; b += len(r[14]) - len(new); c += not new; hit = True
                if show:
                    gone = [p for p in r[14] if p not in new]; came = [p for p in new if p not in r[14]]
                    print(f[-7:-5], r[0], r[1], "| out:", gone, "| in:", came, "| left", len(new))
                r[14] = new
        if hit and not show:
            json.dump(d, open(f, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"tidy: {a} rosters changed, {b} rows dropped, {c} rosters emptied")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data", "--show" in sys.argv)
