"""Take a Seat: the home relay (December 19, 2026).

Legistar's web API turns away datacenter addresses and anything that does not look like a browser, so the nightly
GitHub job cannot read it. This script runs on the Society's always-on machine on a home connection, from its own clone
of the site repository, and does for every registered Legistar government what the job cannot:

  * every night, the next meetings from its calendar (any body, with the governing body's next meeting kept in view);
  * once a week (Sundays) or when missing, the governing body's regular pattern from the last 200 days, which the
    nightly job projects from whenever a read fails, and the governing body's sitting members.

It writes data/seat/*.json and data/seat/legistar.json, commits as The Revere Society and pushes. Standard library only.
Run: python3 .github/scripts/home_relay.py [--people] [--limit N]
"""
import json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(REPO, "data")
sys.path.insert(0, HERE)
import seat_legistar as L

HEAD = {"User-Agent": "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)",
        "Accept": "application/json"}
STAFF = re.compile(r"attorney|clerk|manager|assistant|administrator|secretary|treasurer|director|staff|alternate|auditor|engineer", re.I)
PACE = 0.6


def get(path, q=None):
    url = f"https://webapi.legistar.com/v1/{path}" + ("?" + urllib.parse.urlencode(q, safe="$',") if q else "")
    time.sleep(PACE)
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=25) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True)


def pull():
    """Pull with rebase. A clash with the nightly job's data drops the local work (the next run redoes it);
    a pull that fails for any other reason (no network, no key) leaves everything as it is."""
    if git("pull", "-q", "--rebase").returncode == 0:
        return True
    if any(os.path.isdir(os.path.join(REPO, ".git", d)) for d in ("rebase-merge", "rebase-apply")):
        git("rebase", "--abort"); git("reset", "-q", "--hard", "origin/main")
        print("dropped after a clash")
    return False


def pad(r, n=15):
    return (r + [""] * n)[:n]


def trim(r):
    while r and r[-1] in ("", None, []):
        r.pop()
    return r


def upcoming(client, body, rtime=""):
    today = date.today()
    ev = get(f"{client}/events", {"$filter": f"EventDate ge datetime'{today}' and EventDate lt datetime'{today + timedelta(days=120)}'",
                                  "$orderby": "EventDate asc,EventTime asc", "$top": "60"})
    allm, seen = [], set()                              # the next six by date, the governing body's next one kept in view
    for e in ev:
        for m in L.meetings([e], client):
            if (m[0], m[2]) not in seen:
                seen.add((m[0], m[2])); allm.append(m)
    if body and rtime:                                   # the governing body's usual hour where the calendar leaves it out
        m_ = re.match(r"(\d{1,2})(?::(\d\d))?\s*([AP])M", rtime.upper())
        if m_:
            hh = f"{m_.group(1)}:{m_.group(2)}" if m_.group(2) and m_.group(2) != "00" else m_.group(1)
            for m in allm:
                if not m[1] and m[2].lower() == body.lower():
                    m[1] = f"{hh} {'a.m.' if m_.group(3) == 'A' else 'p.m.'}"
    mt = allm[:6]
    mine = [m for m in allm if body and m[2].lower() == body.lower()]
    if mine and mine[0] not in mt[:3]:
        mt = sorted(mt[:2] + [mine[0]], key=lambda m: m[0])
    return mt


def calendar_html(client):
    """For governments whose web API wants a token (New York City, Lake County IL and others): the public Calendar.aspx
    page, which lists meetings ahead as well as behind."""
    import html as H
    time.sleep(PACE)
    req = urllib.request.Request(f"https://{client}.legistar.com/Calendar.aspx", headers={"User-Agent": HEAD["User-Agent"]})
    t = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")
    today, out, seen = date.today(), [], set()
    for row in re.findall(r'<tr[^>]*class="rg(?:Alt)?Row"[^>]*>(.*?)</tr>', t, re.S):
        cells = [re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) < 5:
            continue
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", cells[1])
        if not m:
            continue
        d = date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        loc = cells[4]
        if d < today or re.search(r"cancel|postpon|deferred", " ".join(cells[2:5]), re.I):
            continue
        link = re.search(r'href="(MeetingDetail\.aspx[^"]+)"', row)
        url = f"https://{client}.legistar.com/" + H.unescape(link.group(1)) if link else f"https://{client}.legistar.com/Calendar.aspx"
        key = (d, cells[0])
        if key in seen:
            continue
        seen.add(key)
        out.append([d.isoformat(), L.tidy_time(cells[3]), cells[0][:80], url] + ([loc[:90]] if loc else []))
    return sorted(out)


def history(client):
    today = date.today()
    ev = get(f"{client}/events", {"$filter": f"EventDate ge datetime'{today - timedelta(days=200)}' and EventDate lt datetime'{today}'",
                                  "$select": "EventDate,EventTime,EventBodyName,EventLocation", "$top": "1000"})
    return [((e.get("EventDate") or "")[:10], L.tidy_time(e.get("EventTime")).replace(" p.m.", " PM").replace(" a.m.", " AM"),
             e.get("EventBodyName") or "", re.sub(r"\s+", " ", e.get("EventLocation") or "").strip()[:90]) for e in ev]


GOVERNING = re.compile(r"^(?:[\w.' -]{0,40}\s)?(board of (?:supervisors|legislators|commissioners|county commissioners|aldermen|trustees|"
                       r"selectmen|education)|county board|city council|common council|county council|county commission|"
                       r"commissioners'? court|county legislature|legislature|metropolitan council|town council|village board|"
                       r"city commission|board of mayor and aldermen|council)$", re.I)


def members(client, body):
    """The sitting members of the governing body: the rule's body when it is one, else the body whose name says it governs
    (December 20, 2026: Milwaukee County's pattern had settled on its Commission on Aging)."""
    bodies = get(f"{client}/bodies", {"$select": "BodyId,BodyName,BodyActiveFlag"})
    named = lambda x: (x.get("BodyName") or "").strip()
    cands = [x for x in bodies if named(x).lower() == (body or "").lower() and GOVERNING.search(named(x))]
    cands += sorted((x for x in bodies if GOVERNING.search(named(x)) and x not in cands and
                     not re.search(r"committee|special|joint|workshop|session|retreat|hearing|budget", named(x), re.I)),
                    key=lambda x: (x.get("BodyActiveFlag") != 1, x.get("BodyId") or 0))
    today = date.today().isoformat()
    for b in cands[:3]:
        out = _sitting(client, b, today)
        if out:
            return out
    return None


def _sitting(client, b, today):
    recs = get(f"{client}/officerecords", {"$filter": f"OfficeRecordBodyId eq {b['BodyId']} and OfficeRecordEndDate ge datetime'{today}' "
                                                      f"and OfficeRecordStartDate le datetime'{today}'"})
    out, seen = [], set()
    for o in recs:
        n, t = (o.get("OfficeRecordFullName") or "").strip(), (o.get("OfficeRecordTitle") or "").strip()
        if not n or n in seen or STAFF.search(t) or re.search(r"\bvacan", n, re.I):
            continue
        seen.add(n); out.append([n, t or "Member"])
    return out if 2 <= len(out) <= 60 else None


def main():
    args = sys.argv[1:]
    people = "--people" in args or date.today().weekday() == 6
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else 10 ** 6
    pull()
    reg = json.load(open(os.path.join(DATA, "seat", "legistar.json")))
    rules = reg.setdefault("r", {})
    files, changed = {}, set()
    ok = bad = streak = got_people = new_rules = 0
    done = {}
    for key, client in sorted(reg.get("c", {}).items())[:limit]:
        if streak >= 8:
            break
        st, i = key.split(":", 1)
        if st not in files:
            p = os.path.join(DATA, "seat", f"{st}.json")
            if not os.path.exists(p):
                continue
            files[st] = json.load(open(p))
        if i not in files[st]["b"]:
            continue
        r = pad(files[st]["b"][i])
        try:
            if client not in done:
                rule = rules.get(client)
                if people or not rule:
                    try:
                        hist = history(client)
                    except urllib.error.HTTPError:
                        hist = []
                    nr = L.infer(hist)
                    if nr and nr != rule and (not rule or nr[0] == rule[0]):     # a body chosen by hand stays chosen
                        rules[client], rule = nr, nr; new_rules += 1
                try:
                    mt0 = upcoming(client, (rule or [""])[0], (rule or ["", "", "", "", "", ""])[5])
                except urllib.error.HTTPError as e:
                    if e.code not in (400, 401, 403):
                        raise
                    allm = calendar_html(client)              # the API wants a token: the public calendar page instead
                    gov = [m for m in allm if L.GOV.search(m[2]) and not L.EXC.search(m[2])]
                    mt0 = sorted(allm[:2] + gov[:1], key=lambda m: m[0]) if gov and gov[0] not in allm[:3] else allm[:6]
                done[client] = (mt0, rule)
            mt, rule = done[client]
            if people and not r[9] and not (rule is None and r[14]):
                try:
                    pp = members(client, rule[0] if rule else "")
                except urllib.error.HTTPError:
                    pp = None
                if pp and pp != r[14]:
                    r[14] = pp; got_people += 1
                    r[12] = r[12] or f"https://{client}.legistar.com/People.aspx"
            ok += 1; streak = 0
        except Exception as e:
            bad += 1; streak += 1
            print("failed", client, str(e)[:80], flush=True)
            continue
        if mt:
            r[10] = mt
        r[3] = r[3] or f"https://{client}.legistar.com/Calendar.aspx"
        r[4] = r[4] or "legistar"
        new = trim(r)
        if new != files[st]["b"][i]:
            files[st]["b"][i] = new; changed.add(st)
    for st in sorted(changed):
        open(os.path.join(DATA, "seat", f"{st}.json"), "w").write(json.dumps(files[st], ensure_ascii=False, separators=(",", ":")) + "\n")
    reg["relay"] = {"date": datetime.now(timezone.utc).isoformat(timespec="minutes"), "ok": ok, "failed": bad,
                    "rules": new_rules, "people": got_people}
    open(os.path.join(DATA, "seat", "legistar.json"), "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(reg["relay"], flush=True)
    if "--nogit" in args:
        return
    git("add", "data")
    if git("diff", "--cached", "--quiet").returncode:
        git("-c", "user.name=The Revere Society", "-c", "user.email=contact@reveresociety.org", "commit", "-q", "-m", "Refresh the watch data")
        for _ in range(4):
            if git("push", "-q").returncode == 0:
                print("pushed"); break
            if not pull():
                break
            time.sleep(5)


if __name__ == "__main__":
    main()
