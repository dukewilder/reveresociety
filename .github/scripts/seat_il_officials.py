"""Take a Seat: the elected head of every Illinois city, village, township and county, from the Comptroller's register
(December 20, 2026).

Every Illinois unit of local government names its chief executive (mayor, village president, township supervisor,
county board chair) in its yearly financial report to the Comptroller, which publishes them all in one file
(files.illinoiscomptroller.gov/LocGov/UnitData.csv). Where a record lists no members, this names that officer.
Only the name and title are kept.

Run: python3 seat_il_officials.py <data dir> [UnitData.csv]
"""
import csv, io, json, os, re, sys, urllib.request

UA = "RevereSocietyBot/1.0 (+https://reveresociety.org/take-a-seat; contact@reveresociety.org)"
URL = "https://files.illinoiscomptroller.gov/LocGov/UnitData.csv"
KIND = {"Township": "m", "Village": "p", "City": "p", "County": "c"}
TITLE = {"supervisor": "Township Supervisor", "super./treas.": "Township Supervisor", "mayor": "Mayor",
         "president": None, "chairperson": "County Board Chair", "chairman": "County Board Chair", "chair": "County Board Chair",
         "executive": "County Executive", "county executive": "County Executive"}


def norm(s):
    s = s.lower().replace("&", "and").replace("mt.", "mount").replace("st.", "saint").replace("ft.", "fort")
    s = re.sub(r"\b(township|twp|village|city|town|county|of|the)\b|[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def main(data, text):
    rows = list(csv.DictReader(io.StringIO(text)))
    path = os.path.join(data, "seat", "IL.json")
    d = json.load(open(path))
    cnty = {norm(r[1]): i[1:] for i, r in d["b"].items() if i[0] == "c"}
    idx = {}
    for i, r in d["b"].items():
        if i[0] == "c":
            idx[("c", norm(r[1]), i[1:])] = i
        elif i[0] == "m":
            idx[("m", norm(r[1]), i[1:6])] = i
        elif i[0] == "p":
            for c in d["p"].get(i, []):
                idx[("p", norm(r[1]), c[1:])] = i
    n = 0
    for r in rows:
        k = KIND.get(r["Description"].strip())
        c = cnty.get(norm(r["County"]))
        if not k or not c:
            continue
        key = idx.get((k, norm(r["UnitName"]) if k != "c" else norm(r["County"]), c))
        t = r["CEOTitle"].strip().lower()
        if not key or t not in TITLE:
            continue
        title = TITLE[t] or ("Village President" if r["Description"].strip() == "Village" else
                             "County Board President" if k == "c" else "Mayor")
        name = re.sub(r"\s+", " ", f"{r['CEOFName']} {r['CEOLName']}").strip()
        if len(name) < 4 or re.search(r"\d|@|vacant|n/a", name, re.I):
            continue
        if name.isupper() or name.islower():
            name = name.title()
        rec = (d["b"][key] + [""] * 15)[:15]
        if rec[14]:
            continue                       # a roster read from the government's own pages stands
        rec[14] = [[name, title]]
        while rec and rec[-1] in ("", None, []):
            rec.pop()
        d["b"][key] = rec
        n += 1
    open(path, "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} Illinois governments given their chief executive")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        text = open(sys.argv[2], encoding="latin-1").read()
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": UA})
        text = urllib.request.urlopen(req, timeout=120).read().decode("latin-1")
    main(sys.argv[1], text)
