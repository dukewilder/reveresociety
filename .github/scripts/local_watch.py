"""Refreshes the state bills behind Have Your Say, and the local government pages and the legislators and members of Congress behind Take a Seat. Runs with refresh.py
on GitHub, standard library only.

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
import json, os, re, socket, sys, time, urllib.parse, urllib.request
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


T0 = time.time()
JOB_MINUTES = 21      # the refresh job stops at 30; refresh.py and state_watch.py run first (about four minutes), and the
                      # commit after this script needs a minute or two, so Take a Seat gets only what is left of 21;
                      # pages time out at 12 seconds here, so a slow site can't hold a thread for long


def budget(cap):
    """Seconds Take a Seat may spend now: what is left of JOB_MINUTES after the four minutes before this script and
    what this script has spent, never more than cap minutes. Sites in flight finish after it, up to a minute."""
    return max(0, min(cap * 60, (JOB_MINUTES - 4) * 60 - (time.time() - T0) - 60))


VENDORS = {"legistar", "primegov", "escribe", "escribemeetings", "civicclerk", "granicus", "iqm2", "boarddocs", "eboardsolutions",
           "boardbook", "diligentoneplatform", "civicweb", "municodemeetings", "destinyhosted", "onbase", "novus", "simbli", "chicago"}


def seat_files():
    folder = os.path.join(DATA, "seat")
    return {f[:2]: json.load(open(os.path.join(folder, f))) for f in sorted(os.listdir(folder)) if f.endswith(".json") and len(f) == 7}


def pad(r, n=15):
    return (r + [""] * n)[:n]


def trim(r):
    while r and r[-1] in ("", None, []):
        r.pop()
    return r


def meetings():
    """Take a Seat: the next meetings, refreshed every run for the governments whose meetings come from a calendar this
    can read in one request (CivicClerk, a CivicPlus calendar or Agenda Center, an IQM2 feed), oldest first, for up to four
    minutes."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_crawl, seat_deep
    from concurrent.futures import ThreadPoolExecutor
    seat_crawl.TIMEOUT = 12
    files, limit = seat_files(), budget(4)
    queue = sorted((pad(r)[13], st, i) for st, d in files.items() for i, r in d["b"].items()
                   if re.search(r"civicclerk|agendacenter|iqm2|granicus\.com/(ViewPublisher|AgendaViewer)|primegov\.com|escribemeetings\.com|chicityclerkelms|civicweb\.net|diligentoneplatform\.com|boardbook\.org", pad(r)[3], re.I)
                   or seat_deep.CIVICPLUS.search(pad(r)[3] + " " + pad(r)[5]))
    t0, done, changed = time.time(), 0, set()

    def one(item):
        if time.time() - t0 > limit:
            return None
        _, st, i = item
        r = pad(files[st]["b"][i])
        a = r[3]
        if "civicclerk" in a:
            mt = seat_deep.meetings_civicclerk(a)
        elif "iqm2" in a.lower():
            mt = seat_deep.meetings_iqm2(a)
        elif "granicus.com" in a.lower():
            mt = seat_deep.meetings_granicus(a)
        elif "primegov.com" in a.lower():
            mt = seat_deep.meetings_primegov(a)
        elif "escribemeetings.com" in a.lower():
            mt = seat_deep.meetings_escribe(a)
        elif "chicityclerkelms" in a.lower():
            mt = seat_deep.meetings_chicago(a)
        elif re.search(r"civicweb\.net|diligentoneplatform\.com", a, re.I):
            mt = seat_deep.meetings_civicweb(a)
        elif "boardbook.org" in a.lower():
            mt = seat_deep.meetings_boardbook(a)
        else:
            mt = seat_deep.meetings_civicplus(re.match(r"https?://[^/]+", r[2]).group(0)) if r[2].startswith("http") else []
            if not mt and a:
                mt = seat_deep.meetings_from_page(a, i[0] == "s")
        mt = seat_deep.tidy(mt, r[0], i[0] == "s")
        if not mt:
            mt = [m for m in (r[10] or []) if (len(m) > 5 and m[5]) or m[0] >= date.today().isoformat()]
            # a regular schedule, and meetings a calendar feed gave that are still ahead, stay until the next full read
        return item, mt

    with ThreadPoolExecutor(16) as ex:
        for res in ex.map(one, queue):
            if not res:
                continue
            (_, st, i), mt = res
            r = pad(files[st]["b"][i])
            r[10], r[13] = mt or "", date.today().isoformat()
            files[st]["b"][i] = trim(r)
            changed.add(st)
            done += 1
    for st in sorted(changed):
        save(f"seat/{st}.json", files[st])
    return f"{done} calendars read in {round(time.time() - t0)} s"


def legistar():
    """Take a Seat: next meetings from Legistar's web API for the governments that keep their calendar there
    (data/seat/legistar.json "c": record id to Legistar client). Legistar turns many datacenters away, so the run stops
    after five refusals in a row and records the result in "probe"; meetings already on file stay until a read succeeds."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_legistar
    path = os.path.join(DATA, "seat", "legistar.json")
    try:
        reg = json.load(open(path))
    except Exception:
        reg = {"c": {}}
    files = seat_files()
    for st, d in files.items():                     # clients named in agendas links join the register
        for i, r in d["b"].items():
            c = seat_legistar.client_of(pad(r)[3])
            if c:
                reg["c"].setdefault(f"{st}:{i}", c)
    ok = bad = streak = 0
    changed = set()
    limit, t0 = budget(3), time.time()
    for key, client in sorted(reg["c"].items()):
        if time.time() - t0 > limit or streak >= 5:
            break
        st, i = key.split(":", 1)
        if st not in files or i not in files[st]["b"]:
            continue
        try:
            mt = seat_legistar.meetings(seat_legistar.fetch(client), client)
            ok += 1; streak = 0
        except Exception:
            bad += 1; streak += 1
            continue
        if mt:
            r = pad(files[st]["b"][i])
            r[10], r[13] = mt, date.today().isoformat()
            files[st]["b"][i] = trim(r)
            changed.add(st)
    today, projected = date.today(), 0           # the regular pattern (reg "r") fills in where no read got through
    jobs = [(k, "", v) for k, v in reg.get("h", {}).items() if k not in reg.get("s", {})]     # "h": patterns from past meetings
    jobs += [(k, c, reg.get("r", {}).get(c)) for k, c in reg["c"].items()] + [(k, "", v) for k, v in reg.get("s", {}).items()]
    for key, client, rule in jobs:                   # "s": schedules set by hand for a record, by its id
        st, i = key.split(":", 1)
        if not rule or st not in files or i not in files[st]["b"]:
            continue
        r = pad(files[st]["b"][i])
        if any(m[0] >= today.isoformat() and not (len(m) > 5 and m[5]) for m in (r[10] or [])):
            continue                                 # meetings read for real win
        hist = key in reg.get("h", {}) and key not in reg.get("s", {}) and not client
        mt = seat_legistar.project(rule, client, today, link=None if client else (r[3] or r[2]), flag=2 if client or hist else 1)
        if mt and mt != r[10]:
            r[10] = mt
            files[st]["b"][i] = trim(r)
            changed.add(st)
            projected += 1
    for st in sorted(changed):
        save(f"seat/{st}.json", files[st])
    reg["probe"] = {"date": datetime.now(timezone.utc).isoformat(timespec="minutes"), "ok": ok, "failed": bad}
    save("seat/legistar.json", reg)
    return f"{ok} Legistar calendars read, {bad} refused, {projected} filled from their regular pattern"


REGISTERED = {"LA": "cps", "PA": "cpm"}     # whose names come from the state's register (seat_registers.py), not from each website, by kind


def registers():
    """Take a Seat (December 22, 2026): the registers a whole state keeps. Rhode Island's posted meetings every run, Utah's once a
    day, Louisiana's elected officials once a week, and Pennsylvania's every two weeks (seat_registers.py)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_registers
    return seat_registers.main(DATA)


def off(r, log, key, why):
    """Take a website off a card with every link that sits on it. The log keeps the address, so no reader brings it back."""
    host = (re.match(r"https?://(?:www\.)?([^/:]+)", r[2]) or ["", ""])[1]
    log["gone"][key] = [r[2], date.today().isoformat(), why]
    for k in (2, 3, 5, 6, 7, 11, 12):
        if k == 2 or not isinstance(r[k], str) or host and host in r[k]:
            r[k] = ""
    r[4] = r[4] if r[3] else ""
    r[10] = [m for m in (r[10] or []) if not (host and host in (m[3] or ""))] or ""


def gone(files, key, err, log):
    """A website whose name no longer exists comes off the card after four reads over at least three weeks. The log keeps the address."""
    if err != "URLError" and err != "gaierror":
        log["n"].pop(key, None)
        return
    st, i = key.split(":", 1); r = pad(files[st]["b"][i])
    host = (re.match(r"https?://([^/:]+)", r[2]) or ["", ""])[1]
    try:
        socket.getaddrinfo(host, 443)
        log["n"].pop(key, None)
        return
    except Exception:
        pass
    first, n = log["n"].get(key, [date.today().isoformat(), 0])
    log["n"][key] = [first, n + 1]
    if n + 1 >= 4 and (date.today() - date.fromisoformat(first)).days >= 21 and not r[9]:
        log["n"].pop(key); off(r, log, key, "no such site")
        files[st]["b"][i] = trim(r)


def seats():
    """Take a Seat (December 18, 2026): re-reads the official websites whose check is oldest, as long as the budget
    allows, and updates each government's agendas page, boards page, openings flag, board portal, next meetings, open
    seats, and members page in data/seat/XX.json. Sites never read go first. A site that fails keeps the links it had
    and moves to the back of the line. Links checked by hand (r[9]) stay."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_crawl, seat_deep
    from concurrent.futures import ThreadPoolExecutor
    seat_crawl.TIMEOUT = 12
    files, limit = seat_files(), budget(8)
    queue = sorted((pad(r)[8], st, i) for st, d in files.items() for i, r in d["b"].items() if pad(r)[2])
    t0, done, changed = time.time(), 0, set()
    try:
        log = json.load(open(os.path.join(DATA, "seat", "gone.json")))
    except Exception:
        log = {"n": {}, "gone": {}}

    def one(item):
        if time.time() - t0 > limit:
            return None
        _, st, i = item
        r = pad(files[st]["b"][i])
        c = seat_crawl.crawl_one({"id": i, "n": r[1], "w": r[2]})
        deep = {}
        if c.get("tk"):
            return item, c, deep
        if not c.get("e") and not c.get("nm"):
            if r[9]:
                c.update({k: v for k, v in (("a", r[3]), ("b", r[5])) if v})
            deep = seat_deep.deep_one({"id": i}, c)
        return item, c, deep

    with ThreadPoolExecutor(16) as ex:
        for res in ex.map(one, queue[:5000]):
            if not res:
                continue
            (_, st, i), c, deep = res
            r = pad(files[st]["b"][i])
            if c.get("tk"):                                # someone else owns the address now: off the card today
                off(r, log, f"{st}:{i}", "taken over: " + c["tk"])
            elif not c.get("e") and not c.get("nm"):
                r[2] = c.get("h") or r[2]
                if not r[9]:
                    # a meeting service found by the vendor pass or the home relay (December 19, 2026) outranks a plain page
                    if not (r[3] and r[4] in VENDORS and (not c.get("a") or c.get("ap", "") not in VENDORS)):
                        r[3], r[4] = c.get("a", ""), c.get("ap", "")
                    r[5], r[6], r[7] = c.get("b", ""), c.get("bo", ""), c.get("gb", "")
                keep = [m for m in (r[10] or []) if (len(m) > 5 and m[5]) or m[0] >= date.today().isoformat()]
                # a regular schedule, and meetings another reader found that are still ahead, stay until this read finds dates
                r[10], r[11], r[13] = deep.get("mt") or keep or "", deep.get("sv", ""), deep.get("dk", "")
                if i[0] in REGISTERED.get(st, "") and len(r[14] or []) > 1:
                    r[12] = deep.get("mb", "") or r[12]                 # the state's own list of officials is on file
                elif deep.get("pp") or not r[14]:      # members found by another pass stay until this read finds its own
                    r[12], r[14] = deep.get("mb", "") or r[12], deep.get("pp") or r[14]
            r[8] = c.get("ck", date.today().isoformat())
            files[st]["b"][i] = trim(r)
            gone(files, f"{st}:{i}", c.get("e", ""), log)
            changed.add(st)
            done += 1
    for st in sorted(changed):
        save(f"seat/{st}.json", files[st])
    save("seat/gone.json", log)
    return f"{done} sites checked in {round(time.time() - t0)} s"


def reps():
    """Who represents each address on Take a Seat: state legislators (Open States' daily CSVs) and members of Congress
    (congress-legislators), once a day. A failed state keeps its old file."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_reps
    try:
        if json.load(open(os.path.join(DATA, "reps", "TX.json"))).get("updated") == date.today().isoformat():
            return "already updated today"
    except Exception:
        pass
    keep = {}
    for f in os.listdir(os.path.join(DATA, "reps")) if os.path.isdir(os.path.join(DATA, "reps")) else []:
        keep[f] = open(os.path.join(DATA, "reps", f)).read()
    msg = seat_reps.build(os.path.join(DATA, "reps"))
    for f, old in keep.items():                      # a state whose legislators didn't load keeps yesterday's names
        new = json.load(open(os.path.join(DATA, "reps", f)))
        if not new["lower"] and not new["upper"] and json.loads(old).get("upper"):
            o = json.loads(old); o["house"], o["senate"], o["lines"] = new["house"], new["senate"], new["lines"]
            open(os.path.join(DATA, "reps", f), "w").write(json.dumps(o, separators=(",", ":")))
    return msg


def tidy():
    """Clean the names on every roster after the readers have run (seat_tidy.py)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_tidy
    import seat_whose
    seat_tidy.main(DATA)
    return seat_whose.main(DATA)                    # then take names off the governments they don't govern (seat_whose.py)


if __name__ == "__main__":
    for name, fn in (("reps", reps), ("bills", bills), ("meetings", meetings), ("legistar", legistar), ("registers", registers), ("seats", seats), ("tidy", tidy)):
        try:
            print(name, fn())
        except Exception as e:
            print(name, "FAILED:", e)
