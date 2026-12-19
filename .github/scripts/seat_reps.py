"""Take a Seat: who represents an address in the legislature and in Congress (December 19, 2026). Dylan: officials may be
named in the tool for information.

Sources, no key needed:
  Open States' current legislators, one CSV a state (data.openstates.org/people/current/XX.csv)
  The congress-legislators project's current members (unitedstates.github.io/congress-legislators/legislators-current.json)

Writes OUT/XX.json: {"lines": the Census vintage whose districts the sitting members were elected on, "lower": {district key: [[name, link, phone, email], ...]}, "upper": {...},
                     "house": {district number: [name, link, phone]}, "senate": [[name, link, phone], ...], "updated": date}
District keys are normalized (lower case, "district" and leading zeros dropped) to match the Census lookup's district
names. Party is left out. Runs here and in local_watch.py; standard library only.

Usage: python3 seat_reps.py OUT_DIR
"""
import csv, io, json, os, re, sys, urllib.request, datetime

UA = {"User-Agent": "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"}
STATES = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK "
          "OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY").split()


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def dkey(s):
    """Matches seat.js's dkey(): 'Berkshire-Hampden-Franklin-Hampshire District' and 'Berkshire, Hampden, Franklin and
    Hampshire' both give 'berkshirehampdenfranklinhampshire'; 'Cheshire 01' gives 'cheshire1'."""
    s = re.sub(r"[^a-z0-9]+", " ", (s or "").lower())
    s = re.sub(r"\b(district|and)\b", " ", s)
    s = re.sub(r"\b0+(\d)", r"\1", s)
    return re.sub(r"\s+", "", s)


def first_link(links):
    parts = [p for p in (links or "").split(";") if p.strip()]
    gov = [p for p in parts if re.search(r"\.gov|\.us|legis|senate|house|assembly", p, re.I)]
    return (gov or parts or [""])[0].strip()


def build(out):
    os.makedirs(out, exist_ok=True)
    cong = json.loads(fetch("https://unitedstates.github.io/congress-legislators/legislators-current.json"))
    us = {}
    for m in cong:
        t = m["terms"][-1]
        st = t["state"]
        row = [m["name"].get("official_full") or f'{m["name"]["first"]} {m["name"]["last"]}', t.get("url", ""), t.get("phone", "")]
        d = us.setdefault(st, {"house": {}, "senate": []})
        if t["type"] == "sen":
            d["senate"].append(row)
        else:
            d["house"].setdefault(str(t.get("district", 0)), []).append(row)
    # Members of Congress sit for their old districts until the new Congress meets, so until then the page looks the
    # address up on the lines they were elected on.
    ends = {m["terms"][-1]["end"] for m in cong if m["terms"][-1]["type"] == "rep"}
    vintage = "ACS2025_Current" if min(ends) > datetime.date.today().isoformat() and min(ends) == "2027-01-03" else "Current_Current"
    n = 0
    for st in STATES:
        rec = {"lower": {}, "upper": {}, "house": us.get(st, {}).get("house", {}), "senate": us.get(st, {}).get("senate", []),
               "updated": datetime.date.today().isoformat(), "lines": vintage}
        try:
            rows = list(csv.DictReader(io.StringIO(fetch(f"https://data.openstates.org/people/current/{st.lower()}.csv"))))
        except Exception as e:
            rows = []
            print(st, "legislators failed:", e)
        for r in rows:
            ch = r.get("current_chamber", "")
            ch = "upper" if ch in ("upper", "legislature") else "lower" if ch == "lower" else ""
            if not ch:
                continue
            rec[ch].setdefault(dkey(r.get("current_district")), []).append(
                [r["name"], first_link(r.get("links")), r.get("capitol_voice") or r.get("district_voice") or "", r.get("email") or ""])
            n += 1
        json.dump(rec, open(f"{out}/{st}.json", "w"), separators=(",", ":"))
    return f"{n} legislators, {len(cong)} members of Congress"


if __name__ == "__main__":
    print(build(sys.argv[1]))
