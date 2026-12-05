"""Keeps data/insurance.json, the insurance section of Permission Slips, current. Standard library only.

Each run reads two independently kept state-by-state tables of driving minimums and one table of workers'
compensation thresholds, and compares them with what the site shows.

  * When both driving tables agree on new liability minimums for a state, on two runs at least a day apart,
    the new numbers go on the site and an issue opens on GitHub so a person can check the rest of that state's entry.
  * When only one table differs, nothing changes. An issue opens if the difference lasts a week.
  * When a state's workers' comp row changes, an issue opens with the old and new text.
  * When a table can't be read for three days, an issue opens, so the watch never goes quiet without anyone knowing.

Issues need GITHUB_TOKEN and GITHUB_REPOSITORY in the environment (the workflow passes them). Without them the
alert is only printed. Everything the watch knows is kept in data/insurance-watch.json."""
import html, json, os, re, time, urllib.request
from datetime import date, timedelta

AUTO_SOURCES = {
    "Insurance Panda": "https://www.insurancepanda.com/4662/state-by-state-auto-insurance-requirements/",
    "CarInsurance.com": "https://www.carinsurance.com/Articles/minimum-liability-car-insurance-requirements-by-state.aspx",
}
WC_SOURCE = ("StartBusinessByState", "https://startbusinessbystate.com/workers-comp-requirements-by-state/")
BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
           "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9"}
ALIASES = {"Washington, D.C.": "District of Columbia", "Washington D.C.": "District of Columbia", "D.C.": "District of Columbia",
           "Washington DC": "District of Columbia", "Hawaiʻi": "Hawaii", "Hawai'i": "Hawaii"}


def fetch(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=BROWSER), timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if attempt == 2:
                raise
            time.sleep(10)


def table_rows(page, names):
    """The first table row for each state name: {name: [cell, cell, ...]} without the name cell."""
    out = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        if not cells:
            continue
        key = re.sub(r"[*†]+$", "", ALIASES.get(cells[0], cells[0])).strip()
        if key in names and key not in out:
            out[key] = cells[1:]
    return out


def triple(text):
    """'25/50/25', '$25,000/$50,000/$25,000' or '0/0/10' as '25/50/25' in thousands."""
    t = text.replace("$", "").replace(",000", "")
    m = re.search(r"(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", t)
    return "/".join(str(int(x)) for x in m.groups()) if m else None


def ours(auto):
    bi = auto.get("bi") or [0, 0]
    return "/".join(str(x // 1000) for x in (bi[0], bi[1], auto["pd"]))


def open_issue(title, body):
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    print("ALERT:", title)
    if not (token and repo):
        return None
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/issues", method="POST",
                                 data=json.dumps({"title": title, "body": body}).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "reveresociety-insurance-watch"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read()).get("html_url")
    except Exception as e:
        print("could not open the issue:", e)
        return None


FOOT = ("\n\nThe insurance watch opened this issue (.github/scripts/insurance_watch.py). The site data is "
        "data/insurance.json, and the watch keeps its notes in data/insurance-watch.json. Close the issue once the entry is checked.")


def run(data_dir, today=None):
    today = today or date.today()
    iso = today.isoformat()
    ins_path, watch_path = os.path.join(data_dir, "insurance.json"), os.path.join(data_dir, "insurance-watch.json")
    ins = json.load(open(ins_path))
    try:
        watch = json.load(open(watch_path))
    except Exception:
        watch = {}
    for k, v in (("sources", {}), ("pending", {}), ("alerted", []), ("applied", []), ("wc", {}), ("alerts", [])):
        watch.setdefault(k, v)
    states = ins["states"]
    by_name = {s["name"]: code for code, s in states.items()}
    changed = False

    def alert(key, title, body):
        if key in watch["alerted"]:
            return
        watch["alerted"].append(key)
        url = open_issue(title, body + FOOT)
        watch["alerts"].append({"date": iso, "title": title, "issue": url})
        watch["alerts"] = watch["alerts"][-60:]

    def source_ok(name, ok, rows=0):
        s = watch["sources"].setdefault(name, {})
        if ok:
            s.update({"read": iso, "rows": rows, "failing_since": None})
            watch["alerted"][:] = [a for a in watch["alerted"] if a != "unreadable:" + name]
        else:
            s["failing_since"] = s.get("failing_since") or iso
            if date.fromisoformat(s["failing_since"]) <= today - timedelta(days=3):
                alert("unreadable:" + name, f"Insurance watch can't read {name}",
                      f"The insurance watch hasn't been able to read {name} since {s['failing_since']}. Until it can, "
                      "changes to that table won't reach the site. The page may have moved or changed its layout.")

    # driving minimums
    readings = {}
    for name, url in AUTO_SOURCES.items():
        try:
            rows = table_rows(fetch(url), by_name)
            got = {by_name[n]: triple(c[0]) for n, c in rows.items() if c and triple(c[0])}
            if len(got) < 45:
                raise ValueError(f"only {len(got)} states read")
            readings[name] = got
            source_ok(name, True, len(got))
        except Exception as e:
            print("insurance source", name, "failed:", e)
            source_ok(name, False)

    for code, st in states.items():
        have = ours(st["auto"])
        seen = {src: got[code] for src, got in readings.items() if code in got}
        differ = {src: v for src, v in seen.items() if v != have}
        pend = watch["pending"].get(code)
        if not differ:
            watch["pending"].pop(code, None)
            continue
        values = set(differ.values())
        agreed = len(readings) == len(AUTO_SOURCES) and len(differ) == len(AUTO_SOURCES) and len(values) == 1
        new = values.pop() if agreed else None
        want = new or "; ".join(f"{s} says {v}" for s, v in sorted(differ.items()))
        if not pend or pend.get("to") != want:
            watch["pending"][code] = {"to": want, "since": iso}
            continue
        since = date.fromisoformat(pend["since"])
        if agreed and since <= today - timedelta(days=1):
            a, b, c = (int(x) * 1000 for x in new.split("/"))
            st["auto"]["bi"] = [a, b] if a else None
            st["auto"]["pd"] = c
            st["auto"]["changed"] = iso
            changed = True
            watch["applied"].append({"date": iso, "state": code, "from": have, "to": new})
            watch["pending"].pop(code, None)
            alert(f"applied:{code}:{new}", f"{st['name']} driving minimums changed to {new}",
                  f"Both tables the watch reads ({', '.join(AUTO_SOURCES)}) now give {st['name']} liability minimums of {new} "
                  f"(thousands of dollars), where the site had {have}. The site shows the new numbers as of {iso}.\n\n"
                  "Check the rest of the state's entry against the state's insurance department. A change in the "
                  "liability minimums often moves the uninsured motorist minimums and the notes with it.")
        elif not agreed and since <= today - timedelta(days=7):
            said = want
            alert(f"differs:{code}:{said}", f"Check {st['name']} driving minimums",
                  f"For a week the tables have disagreed with the site, which shows {have} for {st['name']}. {said}. "
                  "Nothing on the site changed, because the change only goes up on its own when both tables agree.")

    # workers' comp
    wname, wurl = WC_SOURCE
    try:
        rows = table_rows(fetch(wurl), by_name)
        if len(rows) < 45:
            raise ValueError(f"only {len(rows)} states read")
        source_ok(wname, True, len(rows))
        for n, cells in rows.items():
            code, text = by_name[n], (cells[0] if cells else "")
            old = watch["wc"].get(code)
            if old is not None and old != text:
                alert(f"wc:{code}:{text}", f"Check {n} workers' comp rule",
                      f"{wname} changed its {n} row.\n\nBefore: {old}\nNow: {text}\n\nThe site says: {states[code]['wc']}")
            watch["wc"][code] = text
    except Exception as e:
        print("insurance source", wname, "failed:", e)
        source_ok(wname, False)

    if readings and ins.get("checked") != iso:
        ins["checked"] = iso
        changed = True
    if changed:
        open(ins_path, "w").write(json.dumps(ins, ensure_ascii=False, separators=(",", ":")) + "\n")
    watch["run"] = iso
    open(watch_path, "w").write(json.dumps(watch, indent=1, ensure_ascii=False) + "\n")
    return f"{len(readings)} of {len(AUTO_SOURCES)} driving tables read, {len(watch['pending'])} pending, {len(watch['applied'])} applied"
