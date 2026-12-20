"""Take a Seat: school board members from the staff directories of Apptegy (Thrillshare) district sites (December 20, 2026).

About half of the country's school district sites are built on Apptegy, and many list their trustees in the site's own
staff directory under a School Board or Board of Education department. This finds the site's Apptegy organization on
its home page and reads that directory's board members by name and title, for governments with no members on file.

  python3 seat_apptegy.py read <data dir> <out.jsonl> [threads]
  python3 seat_apptegy.py apply <data dir> <in.jsonl> ...
"""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_crawl as C

API = "https://thrillshare-cmsv2.services.thrillshare.com/api/v4/o/{}/cms/directories?search={}&page_size=200"
DEPT = re.compile(r"^(?:[\w .'-]{0,40}\s)?(school board|board of (?:education|trustees|directors|school directors)|board members?|"
                  r"board of ed|boe|trustees?|board)(?: members?)?$", re.I)
TITLE = re.compile(r"\b(board (?:member|president|vice[- ]?president|chair\w*|treasurer|clerk|secretary)|(?:vice[- ])?president\b|"
                   r"trustee|member\b|director\b|chair\w*|clerk|secretary|treasurer)", re.I)
STAFF = re.compile(r"assistant|administrative|superintendent|coordinator|recorder|disbursement|executive secretary|secretary to|"
                   r"clerk to|bookkeeper|specialist|manager|officer|attorney|counsel|aide|teacher|principal|staff|liaison|student", re.I)
GOV_TITLE = re.compile(r"(school )?board (member|president|vice[- ]?president|chair\w*)|trustee|board of (education|trustees)", re.I)


def board(rows):
    out = []
    for x in rows:
        name = re.sub(r"\s+", " ", (x.get("full_name") or "")).strip()
        title = re.sub(r"\s+", " ", (x.get("title") or "")).strip(" ,-")
        dept = re.sub(r"\s+", " ", (x.get("department") or "")).strip()
        if len(name) < 4 or re.search(r"\d|@|vacant", name, re.I) or STAFF.search(title):
            continue
        if not ((DEPT.search(dept) and (not title or TITLE.search(title))) or GOV_TITLE.search(title)):
            continue
        if name.isupper() or name.islower():
            name = name.title()
        if not title or re.fullmatch(r"(?i)members?", title):
            title = "Board Member"
        if all(o[0] != name for o in out):
            out.append([name, title[:60]])
    order = lambda p: (1 if re.search(r"vice", p[1], re.I) else 0 if re.search(r"president|chair", p[1], re.I) else 2, p[0])
    return sorted(out, key=order)[:15] if 3 <= len(out) <= 15 else []


def one(key, r):
    try:
        _, body, _ = C.get(r[2], "text/html")
    except Exception:
        return None
    m = re.search(r"thrillshare-cmsv2\.services\.thrillshare\.com/api/v4/o/(\d+)/", body)
    if not m:
        return None
    rows = []
    for q in ("board", "trustee"):
        try:
            _, b, _ = C.get(API.format(m.group(1), q), "application/json")
            rows += json.loads(b).get("directories", [])
        except Exception:
            pass
    return {"k": key, "org": m.group(1), "pp": board(rows)}


def run_read(data, out, threads=24):
    jobs = []
    for f in sorted(os.listdir(os.path.join(data, "seat"))):
        if re.fullmatch(r"[A-Z]{2}\.json", f):
            for i, r in json.load(open(os.path.join(data, "seat", f)))["b"].items():
                r = (r + [""] * 15)[:15]
                if i[0] in "spmc" and r[2] and not r[14]:
                    jobs.append((f"{f[:2]}:{i}", r))
    print(len(jobs), "sites to look over", flush=True)
    with open(out, "w") as fo, ThreadPoolExecutor(threads) as ex:
        for n, row in enumerate(ex.map(lambda j: one(*j), jobs)):
            if row:
                fo.write(json.dumps(row) + "\n")
            if n % 1000 == 0:
                fo.flush(); print(n, flush=True)


def run_apply(data, paths):
    files, n = {}, 0
    for p in paths:
        for l in open(p):
            o = json.loads(l)
            if not o.get("pp"):
                continue
            st, i = o["k"].split(":", 1)
            if st not in files:
                files[st] = json.load(open(os.path.join(data, "seat", f"{st}.json")))
            r = files[st]["b"].get(i)
            if r is None:
                continue
            r = (r + [""] * 15)[:15]
            if r[14]:
                continue
            r[14] = o["pp"]; n += 1
            while r and r[-1] in ("", None, []):
                r.pop()
            files[st]["b"][i] = r
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{n} governments given their board from an Apptegy directory")


if __name__ == "__main__":
    if sys.argv[1] == "read":
        run_read(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 24)
    else:
        run_apply(sys.argv[2], sys.argv[3:])
