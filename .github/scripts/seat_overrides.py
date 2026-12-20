"""Take a Seat: corrections checked by a person, applied after every automated pass (December 20, 2026).

data/seat/overrides.json {"o": {"ST:id": {"set": {...}, "src": official page, "date": "YYYY-MM-DD", "note": "..."}}}
"set" may hold: name, website, agendas, members_page, members ([[name, title], ...]) and meetings
([[date, time, title, link, place], ...]). A correction stands for a year from its date (meetings only while they are
ahead), then leaves so the readers' own findings show again. Run last in the nightly and monthly passes so no reader
undoes a correction: python3 seat_overrides.py <data dir>
"""
import datetime, json, os, sys

FIELD = {"name": 1, "website": 2, "agendas": 3, "meetings": 10, "members_page": 12, "members": 14}


def main(data):
    p = os.path.join(data, "seat", "overrides.json")
    if not os.path.exists(p):
        return
    reg = json.load(open(p)).get("o", {})
    today = datetime.date.today()
    files, n = {}, 0
    for k, e in reg.items():
        try:
            if datetime.date.fromisoformat(e.get("date", "1900-01-01")) < today - datetime.timedelta(days=365):
                continue
            st, i = k.split(":")
        except ValueError:
            continue
        if st not in files:
            fp = os.path.join(data, "seat", f"{st}.json")
            if not os.path.exists(fp):
                continue
            files[st] = json.load(open(fp))
        r = files[st]["b"].get(i)
        if r is None:
            continue
        r = (r + [""] * 15)[:max(15, len(r))]
        for f, v in e.get("set", {}).items():
            if f not in FIELD:
                continue
            if f == "meetings":
                v = [m for m in v if m and m[0] >= today.isoformat()]
                if not v:
                    continue
            r[FIELD[f]] = v
        while r and r[-1] in ("", None, []):
            r.pop()
        files[st]["b"][i] = r
        n += 1
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} corrections applied")


if __name__ == "__main__":
    main(sys.argv[1])
