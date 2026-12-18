"""Refreshes the FEMA data behind Emergencies in Force. Runs with refresh.py on GitHub, standard library only.

Writes, relative to the site root:
  data/fema.json  federal disaster and emergency declarations by state: every declaration of the past year, and every
                  incident still open that was declared in the past two years (OpenFEMA)
  data/bills/XX.json  for each state and D.C., the bills with an action in the past 60 days, newest first (Open States),
                  and data/bills/index.json with each legislature's sessions. Needs OPENSTATES_API_KEY, a repository
                  secret. Open States allows about ten requests a minute and 250 a day, so each run refreshes the states
                  whose files are oldest until it has spent BUDGET (110) requests; two runs a day refresh every state
                  at least every day and a half.

Town meetings were tried here on December 17, 2026 and dropped the same night: Legistar and PrimeGov reach only 72 cities
and counties, and every tool has to work for a reader in any state and any town (Dylan, December 18, 2026)."""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
UA = {"User-Agent": "reveresociety.org data refresh (contact@reveresociety.org)"}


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
    if "/" in name:
        os.makedirs(os.path.join(DATA, os.path.dirname(name)), exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    open(os.path.join(DATA, name), "w").write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("saved", name)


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



OS = "https://v3.openstates.org"
STATES = "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split()
BUDGET = int(os.environ.get("OPENSTATES_BUDGET", "110"))   # Open States allows 250 requests a day; two runs spend 220
PAGES = 3   # twenty bills a page, so up to sixty bills a state


def os_get(path, params, key):
    q = urllib.parse.urlencode({**params, "apikey": key}, doseq=True)
    for attempt in range(5):
        try:
            time.sleep(6.5)   # under ten a minute
            return get(f"{OS}{path}?{q}", tries=1)
        except Exception as e:
            if "429" in str(e) or "502" in str(e) or "503" in str(e):
                time.sleep(30 * (attempt + 1))
                continue
            raise
    raise RuntimeError("Open States kept refusing")


def bills():
    key = os.environ.get("OPENSTATES_API_KEY")
    if not key:
        return "skipped: no OPENSTATES_API_KEY"
    ipath = os.path.join(DATA, "bills", "index.json")
    index = json.load(open(ipath)) if os.path.exists(ipath) else {"states": {}}
    spent = 0
    if not index.get("sessions_checked") or index["sessions_checked"] < date.today().isoformat():
        sessions = {}
        for page in (1, 2):
            res = os_get("/jurisdictions", {"classification": "state", "per_page": 52, "page": page, "include": "legislative_sessions"}, key)
            spent += 1
            for j in res["results"]:
                m = re.search(r"/(?:state|district):(\w\w)/", j["id"])
                if m and m.group(1) in STATES:
                    sessions[m.group(1)] = [[x["name"], x.get("start_date") or "", x.get("end_date") or ""]
                                            for x in j.get("legislative_sessions", []) if (x.get("start_date") or "") >= "2024"]
            if res["pagination"]["max_page"] <= page:
                break
        index["sessions"] = sessions
        index["sessions_checked"] = date.today().isoformat()
    today = date.today().isoformat()
    since = (date.today() - timedelta(days=60)).isoformat()
    order = sorted(STATES, key=lambda s: index["states"].get(s, ""))
    done = []
    for st in order:
        if spent + PAGES > BUDGET:
            break
        jur = "ocd-jurisdiction/country:us/district:dc/government" if st == "dc" else f"ocd-jurisdiction/country:us/state:{st}/government"
        out, recent = [], True
        for page in range(1, PAGES + 1):
            params = {"jurisdiction": jur, "sort": "latest_action_desc", "per_page": 20, "page": page}
            if recent:
                params["action_since"] = since
            res = os_get("/bills", params, key)
            spent += 1
            for b in res["results"]:
                kinds = b.get("classification") or []
                if not any(k in ("bill", "constitutional amendment", "joint resolution") for k in kinds):
                    continue   # memorials and ceremonial resolutions
                d = (b.get("latest_action_date") or "")[:10]
                if not d or d > today:
                    continue   # a future effective date is not an action
                out.append([b["identifier"], re.sub(r"\s+", " ", b["title"]).strip()[:300], d,
                            (b.get("latest_action_description") or "").strip()[:160], (b.get("latest_passage_date") or "")[:10],
                            [x.title() for x in (b.get("subject") or [])][:4], b["openstates_url"]])
            if page >= res["pagination"]["max_page"]:
                break
        if not out and spent < BUDGET:
            # out of session with nothing moving: show the latest bills the legislature acted on, whenever that was
            recent = False
            res = os_get("/bills", {"jurisdiction": jur, "sort": "latest_action_desc", "per_page": 20, "page": 1}, key)
            spent += 1
            for b in res["results"]:
                d = (b.get("latest_action_date") or "")[:10]
                if d and d <= today and any(k in ("bill", "constitutional amendment", "joint resolution") for k in (b.get("classification") or [])):
                    out.append([b["identifier"], re.sub(r"\s+", " ", b["title"]).strip()[:300], d, (b.get("latest_action_description") or "").strip()[:160],
                                (b.get("latest_passage_date") or "")[:10], [x.title() for x in (b.get("subject") or [])][:4], b["openstates_url"]])
        save(f"bills/{st}.json", {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "since": since if recent else None, "bills": out})
        index["states"][st] = datetime.now(timezone.utc).isoformat(timespec="minutes")
        done.append(st)
    save("bills/index.json", index)
    return f"{len(done)} states, {spent} requests"


if __name__ == "__main__":
    for name, fn in (("fema", fema), ("bills", bills)):
        try:
            print(name, fn())
        except Exception as e:
            print(name, "FAILED:", e)
