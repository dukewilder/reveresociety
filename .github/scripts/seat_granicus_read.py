"""Every government whose meetings link is a Granicus view: its feed, read on the home relay each night.
Run: python3 seat_granicus_read.py <data dir> <out.jsonl>"""
import json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_granicus as G
data, outp = sys.argv[1], sys.argv[2]
jobs = []
for f in sorted(os.listdir(os.path.join(data, "seat"))):
    if len(f) != 7 or not f.endswith(".json"):
        continue
    for i, r in json.load(open(os.path.join(data, "seat", f)))["b"].items():
        r = (r + [""] * 15)[:15]
        if re.search(r"granicus\.com/.*view_id=\d+", r[3] or ""):
            jobs.append((f"{f[:2]}:{i}", r[3], i[0] == "s"))


def one(j):
    k, url, school = j
    time.sleep(0.3)
    mt, rule = G.meetings(url, school=school)
    return {"k": k, "link": re.sub(r"ViewPublisherRSS\.php", "ViewPublisher.php", url.split("&")[0]), "mt": mt, "rule": rule}


with ThreadPoolExecutor(8) as ex, open(outp, "w") as fo:
    for r in ex.map(one, jobs):
        if r["mt"] or r["rule"]:
            fo.write(json.dumps(r) + "\n")
print(len(jobs), "Granicus views read")
