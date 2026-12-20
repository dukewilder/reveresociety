"""Take a Seat: rosters read by hand from the official pages of the largest governments whose pages the readers can't
parse (December 20, 2026), kept honest by a monthly check.

data/seat/hand_people.json {"ST:id": {"src": official page, "pp": [[name, title], ...], "checked": date}}
apply: writes each roster onto its record where the record has none, or where it came from this file before.
check: fetches each source page as RevereSocietyBot and keeps a roster only while at least half its surnames still
appear there; a roster that fails is taken off the card and left in the file marked "stale" for a person to read again.
A page that refuses the reader can't be checked, so its roster shows for 120 days from the day a person read it ("added")
and then leaves the card until someone reads the page again.

Run: python3 seat_hand_people.py check <data dir>    then    python3 seat_hand_people.py apply <data dir>
"""
import datetime, html, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_crawl as C


def fold(s):
    s = html.unescape(s).replace("\u2019", "'").replace("\u2018", "'").replace("&#8217;", "'")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def surname(n):
    parts = [p for p in re.sub(r"\b(jr|sr|ii|iii|iv|dr|md|phd)\b\.?|[,\"“”()]", " ", fold(n)).split() if len(p) > 1]
    return parts[-1] if parts else ""


def check(data):
    p = os.path.join(data, "seat", "hand_people.json")
    reg = json.load(open(p))
    today = datetime.date.today().isoformat()
    for k, e in reg.items():
        try:
            _, body, _ = C.get(e["src"])
        except Exception:
            continue                                 # the page didn't answer: keep the roster until it does
        text = fold(re.sub(r"<[^>]+>", " ", body))
        seen = sum(1 for n, _ in e["pp"] if surname(n) and re.search(r"\b" + re.escape(surname(n)) + r"\b", text))
        if seen * 2 >= len(e["pp"]):
            e["checked"] = today
            e.pop("stale", None)
        else:
            e["stale"] = today
    open(p, "w").write(json.dumps(reg, ensure_ascii=False, indent=1) + "\n")


def apply(data):
    reg = json.load(open(os.path.join(data, "seat", "hand_people.json")))
    files, n = {}, 0
    cutoff = (datetime.date.today() - datetime.timedelta(days=120)).isoformat()
    for k, e in reg.items():
        fresh = max(e.get("checked", ""), e.get("added", "")) >= cutoff
        st, i = k.split(":")
        if st not in files:
            files[st] = json.load(open(os.path.join(data, "seat", f"{st}.json")))
        r = files[st]["b"].get(i)
        if r is None:
            continue
        r = (r + [""] * 15)[:15]
        mine = r[12] == e["src"]
        if e.get("stale") or not fresh:
            if mine:
                r[14] = ""
        elif not r[14] or mine:
            r[14], r[12] = e["pp"], e["src"]
            n += 1
        while r and r[-1] in ("", None, []):
            r.pop()
        files[st]["b"][i] = r
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} rosters read by hand from official pages")


if __name__ == "__main__":
    {"check": check, "apply": apply}[sys.argv[1]](sys.argv[2])
