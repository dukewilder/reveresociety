"""Refreshes the state bills behind Have Your Say. Runs with refresh.py on GitHub, standard library only.

Writes, relative to the site root:
  data/bills/XX.json  for each state and D.C., the sixty bills with the latest action, newest first (Open States),
                  and data/bills/index.json with each legislature's sessions. Needs OPENSTATES_API_KEY, a repository
                  secret. Open States allows about ten requests a minute and 250 a day, so each run refreshes the states
                  whose files are oldest, each state once a day, up to BUDGET (235) requests a day across runs and RUN_CAP (165)
                  in one run, so a single run a day refreshes every state.

FEMA's declarations were listed on Emergencies in Force until December 18, 2026. Its records of incidents still open are
mostly fire grants never closed out, not emergencies in force, and no source lists the governors' own proclamations, so
the state side of Emergencies came off. Town meetings were tried here on December 17, 2026 and dropped the same night: Legistar and PrimeGov reach only 72 cities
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




def os_get(path, params, key):
    q = urllib.parse.urlencode({**params, "apikey": key}, doseq=True)
    for attempt in range(3):
        try:
            time.sleep(6.2)   # under ten a minute
            return get(f"{OS}{path}?{q}", tries=1)
        except Exception as e:
            if "429" in str(e) or "502" in str(e) or "503" in str(e):
                time.sleep(30 * (attempt + 1))   # a 429 that outlasts this is the daily cap; the caller stops for the day
                continue
            raise
    raise RuntimeError("Open States kept refusing")


OS = "https://v3.openstates.org"
STATES = "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split()
BUDGET = int(os.environ.get("OPENSTATES_BUDGET", "235"))   # Open States allows 250 requests a day; this is the day's share
# for every run together, so one run or two a day fills each state once (51 states x 3 pages, plus the sessions)
RUN_CAP = 165   # one run stays inside the workflow's 30 minutes at 6.2 seconds a request
PAGES = 3   # twenty bills a page, so up to sixty bills a state



def bills():
    key = os.environ.get("OPENSTATES_API_KEY")
    if not key:
        return "skipped: no OPENSTATES_API_KEY"
    ipath = os.path.join(DATA, "bills", "index.json")
    index = json.load(open(ipath)) if os.path.exists(ipath) else {"states": {}}
    # requests are counted per day (UTC, as Open States counts them) across runs, and each state is refreshed at most once a day
    day = datetime.now(timezone.utc).date().isoformat()
    used = index.get("spent", {})
    spent = used.get("n", 0) if used.get("day") == day else 0
    if not index.get("sessions_checked") or index["sessions_checked"] < day:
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
        index["sessions_checked"] = day
    today = date.today().isoformat()
    order = sorted(STATES, key=lambda s: index["states"].get(s, ""))
    done = []
    start = spent
    for st in order:
        if spent + PAGES > BUDGET or spent - start + PAGES > RUN_CAP:
            break
        if index["states"].get(st, "")[:10] == day:
            continue
        jur = "ocd-jurisdiction/country:us/district:dc/government" if st == "dc" else f"ocd-jurisdiction/country:us/state:{st}/government"
        out = []
        # the sixty bills with the latest action, in session or out. A latest action dated after today is a date the
        # bill takes effect, kept so the page can show what becomes law next
        try:
            pages = []
            for page in range(1, PAGES + 1):
                res = os_get("/bills", {"jurisdiction": jur, "sort": "latest_action_desc", "per_page": 20, "page": page}, key)
                spent += 1
                pages.append(res)
                if page >= res["pagination"]["max_page"]:
                    break
        except Exception as e:
            print("bills stopped at", st, e)
            spent = BUDGET
            break
        for res in pages:
            for b in res["results"]:
                if not any(k in ("bill", "constitutional amendment", "joint resolution") for k in (b.get("classification") or [])):
                    continue   # memorials and ceremonial resolutions
                d = (b.get("latest_action_date") or "")[:10]
                if not d:
                    continue
                out.append([b["identifier"], re.sub(r"\s+", " ", b["title"]).strip()[:300], d,
                            (b.get("latest_action_description") or "").strip()[:160], (b.get("latest_passage_date") or "")[:10],
                            [x.title() for x in (b.get("subject") or [])][:4], b["openstates_url"]])
        save(f"bills/{st}.json", {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "bills": out})
        index["states"][st] = datetime.now(timezone.utc).isoformat(timespec="minutes")
        done.append(st)
        index["spent"] = {"day": day, "n": spent}
        save("bills/index.json", index)
    index["spent"] = {"day": day, "n": spent}
    save("bills/index.json", index)
    return f"{len(done)} states, {spent} requests"


if __name__ == "__main__":
    for name, fn in (("bills", bills),):
        try:
            print(name, fn())
        except Exception as e:
            print(name, "FAILED:", e)
