"""Refreshes the local data behind the tools' state and town sections. Runs with refresh.py on GitHub, standard library only.

Writes, relative to the site root:
  data/meetings.json  the next 30 days of public meetings for the cities and counties whose clerks publish them through
                      Legistar or PrimeGov, with each agenda and, for Legistar, the substantive items on it
  data/fema.json      federal disaster and emergency declarations by state: every incident still open, and every
                      declaration of the past year (OpenFEMA)

The place list was built December 17, 2026 by testing every U.S. city over 100,000 people and every county over 500,000
against both systems' public APIs and keeping those with current meetings; each Legistar site was matched to its city by
the name it gives itself. Add a place by adding a line to PLACES."""
import json, os, re, sys, time, urllib.parse, urllib.request, concurrent.futures as cf
from datetime import date, datetime, timedelta, timezone

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
# Legistar's API sits behind Akamai, which turns away a bare script; it answers a browser's user agent
BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
           "Accept": "application/json"}
UA = {"User-Agent": "reveresociety.org data refresh (contact@reveresociety.org)"}
# state, name, city or county, system, the system's name for it
PLACES = [["AZ", "Mesa", "city", "legistar", "mesa"],
    ["AZ", "Phoenix", "city", "legistar", "phoenix"],
    ["CA", "Costa Mesa", "city", "legistar", "costamesa"],
    ["CA", "Fontana", "city", "legistar", "fontana"],
    ["CA", "Fresno", "city", "legistar", "fresno"],
    ["CA", "Fresno County", "county", "legistar", "fresnocounty"],
    ["CA", "Fullerton", "city", "legistar", "fullerton"],
    ["CA", "Hayward", "city", "legistar", "hayward"],
    ["CA", "Hesperia", "city", "legistar", "hesperia"],
    ["CA", "Huntington Beach", "city", "legistar", "huntingtonbeach"],
    ["CA", "Long Beach", "city", "primegov", "longbeach"],
    ["CA", "Menifee", "city", "primegov", "cityofmenifee"],
    ["CA", "Murrieta", "city", "legistar", "murrieta"],
    ["CA", "Oakland", "city", "legistar", "oakland"],
    ["CA", "Pomona", "city", "legistar", "pomona"],
    ["CA", "Rancho Cucamonga", "city", "primegov", "ranchocucamonga"],
    ["CA", "Rialto", "city", "legistar", "rialto"],
    ["CA", "Sacramento", "city", "legistar", "sacramento"],
    ["CA", "Salinas", "city", "legistar", "salinas"],
    ["CA", "San Bernardino County", "county", "legistar", "sanbernardino"],
    ["CA", "San Jose", "city", "legistar", "sanjose"],
    ["CA", "San Mateo", "city", "primegov", "sanmateo"],
    ["CA", "San Mateo County", "county", "legistar", "sanmateocounty"],
    ["CA", "Santa Clara", "city", "legistar", "santaclara"],
    ["CA", "Santa Clara County", "county", "primegov", "santaclaracounty"],
    ["CA", "Stockton", "city", "legistar", "stockton"],
    ["CA", "Visalia", "city", "legistar", "visalia"],
    ["CO", "Colorado Springs", "city", "legistar", "coloradosprings"],
    ["CO", "Denver", "city", "legistar", "denver"],
    ["CO", "Douglas County", "county", "legistar", "douglascounty"],
    ["FL", "Clearwater", "city", "legistar", "clearwater"],
    ["FL", "Deltona", "city", "legistar", "deltona"],
    ["FL", "Fort Lauderdale", "city", "legistar", "fortlauderdale"],
    ["FL", "Hillsborough County", "county", "legistar", "hillsboroughcounty"],
    ["FL", "Miramar", "city", "legistar", "miramar"],
    ["FL", "Palm Coast", "city", "primegov", "palmcoast"],
    ["ID", "Nampa", "city", "primegov", "nampa"],
    ["IL", "Joliet", "city", "legistar", "joliet"],
    ["IL", "Naperville", "city", "legistar", "naperville"],
    ["MA", "Boston", "city", "legistar", "boston"],
    ["MD", "Baltimore", "city", "legistar", "baltimore"],
    ["MN", "Saint Paul", "city", "legistar", "stpaul"],
    ["MO", "Kansas City", "city", "legistar", "kansascity"],
    ["NJ", "Newark", "city", "legistar", "newark"],
    ["NV", "Las Vegas", "city", "primegov", "lasvegas"],
    ["NV", "North Las Vegas", "city", "primegov", "cityofnorthlasvegas"],
    ["NV", "Reno", "city", "primegov", "reno"],
    ["OH", "Columbus", "city", "legistar", "columbus"],
    ["OH", "Toledo", "city", "legistar", "toledo"],
    ["OK", "Oklahoma County", "county", "legistar", "oklahomacounty"],
    ["OR", "Salem", "city", "legistar", "salem"],
    ["PA", "Pittsburgh", "city", "legistar", "pittsburgh"],
    ["TN", "Nashville", "city", "legistar", "nashville"],
    ["TX", "Corpus Christi", "city", "legistar", "corpuschristi"],
    ["TX", "Killeen", "city", "legistar", "killeen"],
    ["TX", "League City", "city", "legistar", "leaguecity"],
    ["TX", "McKinney", "city", "legistar", "mckinney"],
    ["TX", "Mesquite", "city", "legistar", "mesquite"],
    ["TX", "New Braunfels", "city", "legistar", "newbraunfels"],
    ["TX", "Plano", "city", "legistar", "plano"],
    ["TX", "Round Rock", "city", "legistar", "roundrock"],
    ["TX", "San Antonio", "city", "primegov", "sanantonio"],
    ["UT", "West Jordan", "city", "primegov", "westjordan"],
    ["VA", "Alexandria", "city", "legistar", "alexandria"],
    ["VA", "Hampton", "city", "legistar", "hampton"],
    ["WA", "Bellevue", "city", "legistar", "bellevue"],
    ["WA", "King County", "county", "legistar", "kingcounty"],
    ["WA", "Renton", "city", "primegov", "renton"],
    ["WA", "Seattle", "city", "legistar", "seattle"],
    ["WI", "Madison", "city", "legistar", "madison"],
    ["WI", "Milwaukee", "city", "legistar", "milwaukee"],
    ["WI", "Milwaukee County", "county", "legistar", "milwaukeecounty"]]
# the incorporated towns inside each county listed above (Census Bureau, 2024 estimates), so a reader in a town is shown
# the county's meetings too
COUNTY_TOWNS = {"CA|Fresno County": ["Clovis", "Coalinga", "Firebaugh", "Fowler", "Fresno", "Huron", "Kerman", "Kingsburg", "Mendota", "Orange Cove", "Parlier", "Reedley", "San Joaquin", "Sanger", "Selma"], "CA|San Bernardino County": ["Adelanto", "Apple Valley", "Barstow", "Big Bear Lake", "Chino", "Chino Hills", "Colton", "Fontana", "Grand Terrace", "Hesperia", "Highland", "Loma Linda", "Montclair", "Needles", "Ontario", "Rancho Cucamonga", "Redlands", "Rialto", "San Bernardino", "Twentynine Palms", "Upland", "Victorville", "Yucaipa", "Yucca Valley"], "CA|San Mateo County": ["Atherton", "Belmont", "Brisbane", "Burlingame", "Colma", "Daly City", "East Palo Alto", "Foster City", "Half Moon Bay", "Hillsborough", "Menlo Park", "Millbrae", "Pacifica", "Portola Valley", "Redwood City", "San Bruno", "San Carlos", "San Mateo", "South San Francisco", "Woodside"], "CA|Santa Clara County": ["Campbell", "Cupertino", "Gilroy", "Los Altos", "Los Altos Hills", "Los Gatos", "Milpitas", "Monte Sereno", "Morgan Hill", "Mountain View", "Palo Alto", "San Jose", "Santa Clara", "Saratoga", "Sunnyvale"], "CO|Douglas County": ["Aurora", "Castle Pines", "Castle Rock", "Larkspur", "Littleton", "Lone Tree", "Parker"], "FL|Hillsborough County": ["Plant City", "Tampa", "Temple Terrace"], "OK|Oklahoma County": ["Arcadia", "Bethany", "Choctaw", "Del City", "Edmond", "Forest Park", "Harrah", "Jones", "Lake Aluma", "Luther", "Midwest City", "Nichols Hills", "Nicoma Park", "Oklahoma City", "Smith Village", "Spencer", "The Village", "Valley Brook", "Warr Acres", "Woodlawn Park"], "WA|King County": ["Algona", "Auburn", "Beaux Arts Village", "Bellevue", "Black Diamond", "Bothell", "Burien", "Carnation", "Clyde Hill", "Covington", "Des Moines", "Duvall", "Enumclaw", "Federal Way", "Hunts Point", "Issaquah", "Kenmore", "Kent", "Kirkland", "Lake Forest Park", "Maple Valley", "Medina", "Mercer Island", "Milton", "Newcastle", "Normandy Park", "North Bend", "Pacific", "Redmond", "Renton", "Sammamish", "SeaTac", "Seattle", "Shoreline", "Skykomish", "Snoqualmie", "Tukwila", "Woodinville", "Yarrow Point"], "WI|Milwaukee County": ["Bayside", "Brown Deer", "Cudahy", "Fox Point", "Franklin", "Glendale", "Greendale", "Greenfield", "Hales Corners", "Milwaukee", "Oak Creek", "River Hills", "Shorewood", "South Milwaukee", "St. Francis", "Wauwatosa", "West Allis", "West Milwaukee", "Whitefish Bay"]}
FLAG = re.compile(r"\b(tax|taxes|fee|fees|budget|bond|levy|rate|rates|contract|agreement|purchase|zoning|rezon\w*|annex\w*|ordinance|police|million|appropriat\w*|assessment|incentive|abatement|eminent|condemn\w*|dollars?)", re.I)
SKIP = re.compile(r"^(call (meeting )?to order|roll call|pledge|invocation|adjourn|approval of (the )?(agenda|minutes)|minutes|public comment|citizen communication|consent agenda|presentations?|proclamations?|executive session|closed session)\b", re.I)


def get(url, headers=UA, raw=False, tries=3):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                body = r.read().decode("utf-8", "replace")
                return body if raw else json.loads(body)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(3 * (attempt + 1))


def save(name, obj):
    os.makedirs(DATA, exist_ok=True)
    open(os.path.join(DATA, name), "w").write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("saved", name)


def clock(t):
    """Legistar and PrimeGov both give times like 9:30 AM; keep them as given, minus a leading zero."""
    return re.sub(r"^0", "", (t or "").strip()) or None


def legistar(slug):
    today = date.today()
    q = urllib.parse.quote(f"EventDate ge datetime'{today}' and EventDate lt datetime'{today + timedelta(days=30)}'")
    evs = get(f"https://webapi.legistar.com/v1/{slug}/events?$filter={q}&$orderby=EventDate", BROWSER)
    out = []
    for e in evs:
        status = (e.get("EventAgendaStatusName") or "").strip()
        ev = {"d": e["EventDate"][:10], "t": clock(e.get("EventTime")), "body": (e.get("EventBodyName") or "").strip(),
              "loc": (e.get("EventLocation") or "").strip()[:140], "agenda": e.get("EventAgendaFile"),
              "page": e.get("EventInSiteURL"), "x": "cancelled" in status.lower(), "items": []}
        if not ev["x"]:
            try:
                time.sleep(0.4)
                items = get(f"https://webapi.legistar.com/v1/{slug}/events/{e['EventId']}/eventitems?AgendaNote=0&MinutesNote=0&Attachments=0", BROWSER)
                keep = []
                for i in items:
                    title = re.sub(r"\s+", " ", (i.get("EventItemTitle") or "")).strip()
                    if len(title) < 25 or SKIP.match(title) or title.endswith(":"):
                        continue
                    keep.append([bool(FLAG.search(title)), (i.get("EventItemAgendaNumber") or "").strip(),
                                 title[:260] + ("…" if len(title) > 260 else ""), (i.get("EventItemMatterType") or "").strip()])
                keep.sort(key=lambda k: not k[0])
                ev["items"] = [[int(k[0])] + k[1:] for k in keep[:12]]
                ev["n"] = len(keep)
            except Exception as err:
                print(" items failed", slug, e["EventId"], err)
        out.append(ev)
    return out, f"https://{slug}.legistar.com/Calendar.aspx"


def primegov(slug):
    base = f"https://{slug}.primegov.com"
    out = []
    for m in get(f"{base}/api/v2/PublicPortal/ListUpcomingMeetings", BROWSER):
        d = (m.get("dateTime") or "")[:10]
        if not d or d < date.today().isoformat() or d >= (date.today() + timedelta(days=30)).isoformat():
            continue
        docs = m.get("documentList") or []
        html = next((x for x in docs if x.get("compileOutputType") == 3), None)
        pdf = next((x for x in docs if x.get("compileOutputType") == 1 and "agenda" in (x.get("templateName") or "").lower()), None)
        out.append({"d": d, "t": clock(m.get("time")), "body": (m.get("title") or "").strip(), "loc": (m.get("location") or "").strip()[:140],
                    "agenda": f"{base}/Public/CompiledDocument?meetingTemplateId={pdf['templateId']}&compileOutputType=1" if pdf else None,
                    "page": f"{base}/Portal/Meeting?meetingTemplateId={html['templateId']}" if html else None, "x": False, "items": []})
    return sorted(out, key=lambda e: (e["d"], e["t"] or "")), f"{base}/public/portal"


def meetings():
    def one(p):
        st, name, kind, system, slug = p
        try:
            evs, home = (legistar if system == "legistar" else primegov)(slug)
            return {"st": st, "name": name, "kind": kind, "src": system, "home": home, "events": evs}
        except Exception as err:
            print(" failed", name, err)
            return None
    with cf.ThreadPoolExecutor(3) as ex:
        res = [r for r in ex.map(one, PLACES) if r]
    if len(res) < len(PLACES) * 0.6:
        raise RuntimeError(f"only {len(res)} of {len(PLACES)} places answered; keeping the last file")
    save("meetings.json", {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "places": res, "towns": COUNTY_TOWNS})
    return sum(len(r["events"]) for r in res)


KIND = {"DR": "Major disaster", "EM": "Emergency", "FM": "Fire management"}


def fema():
    """Every federal declaration whose incident is still open, declared in the past two years, and every declaration of
    the past year. Older rows with no end date are records FEMA never closed out, not incidents still under way."""
    since1, since2 = (date.today() - timedelta(days=365)).isoformat(), (date.today() - timedelta(days=730)).isoformat()
    sel = "disasterNumber,state,declarationType,declarationDate,incidentType,declarationTitle,incidentBeginDate,incidentEndDate,designatedArea,ihProgramDeclared,iaProgramDeclared,paProgramDeclared,hmProgramDeclared"
    flt = f"declarationDate ge '{since1}' or (incidentEndDate eq null and declarationDate ge '{since2}')"
    rows, skip = [], 0
    while True:
        q = urllib.parse.urlencode({"$filter": flt, "$select": sel, "$top": 1000, "$skip": skip, "$orderby": "declarationDate desc"})
        page = get("https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries?" + q)["DisasterDeclarationsSummaries"]
        rows += page
        skip += 1000
        if len(page) < 1000:
            break
    by = {}
    for r in rows:
        k = (r["state"], r["disasterNumber"])
        d = by.setdefault(k, {"n": r["disasterNumber"], "type": KIND.get(r["declarationType"], r["declarationType"]),
                              "title": r["declarationTitle"].title().replace(" And ", " and ").replace(" Of ", " of "),
                              "incident": r["incidentType"], "declared": r["declarationDate"][:10],
                              "begin": (r["incidentBeginDate"] or "")[:10], "end": (r["incidentEndDate"] or "")[:10] or None,
                              "areas": [], "help": set()})
        area = re.sub(r" \(County\)$", " County", r["designatedArea"] or "")
        if area and area not in d["areas"]:
            d["areas"].append(area)
        for f, label in (("ihProgramDeclared", "Aid to households"), ("iaProgramDeclared", "Aid to households"),
                         ("paProgramDeclared", "Aid to local governments"), ("hmProgramDeclared", "Hazard mitigation money")):
            if r.get(f):
                d["help"].add(label)
    states = {}
    for (st, _), d in sorted(by.items(), key=lambda kv: kv[1]["declared"], reverse=True):
        d["areas"].sort()
        d["help"] = sorted(d["help"])
        states.setdefault(st, []).append(d)
    save("fema.json", {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "states": states})
    return len(by)


if __name__ == "__main__":
    for name, fn in (("fema", fema), ("meetings", meetings)):
        try:
            print(name, fn())
        except Exception as e:
            print(name, "FAILED:", e)
