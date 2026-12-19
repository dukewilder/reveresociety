"""Undo site-finder mistakes where one township's or town's website was handed to every same-named government in the
state (Jackson Township, Franklin County, Ohio, given to 37 Jacksons). A website shared by several towns or places of
the same name stays only with the one whose county the web address names; the rest lose the site and everything read
from it (agendas link, meetings, members page, people, schedule rule). A town given its county's website loses it too.
Hand-checked records are never touched.
Run: python3 tools/seat_site_dedupe.py <data dir>"""
import json, os, re, sys, glob

HOST = re.compile(r"^https?://(?:www\.)?([^/]+)", re.I)


def host(u):
    m = HOST.match(u or "")
    return m.group(1).lower() if m else ""


def norm(u):
    return re.sub(r"^https?://(?:www\.)?", "", (u or "").lower()).rstrip("/")


def words(n):
    n = re.sub(r"\b(city|town|village|borough|township|charter|of|the|plantation)\b", " ", n.lower())
    return "".join(re.findall(r"[a-z0-9]+", n))


def slug(n):
    return re.sub(r"[^a-z]", "", re.sub(r"(?i)\b(county|parish|borough|municipio|census area|city and)\b", "", n).lower())


def main(data):
    files = {os.path.basename(f)[:2]: json.load(open(f)) for f in sorted(glob.glob(os.path.join(data, "seat", "??.json")))}
    lf = os.path.join(data, "seat", "legistar.json")
    reg = json.load(open(lf))
    groups = {}
    for st, d in files.items():
        for i, r in d["b"].items():
            r = (r + [""] * 15)[:15]
            if i[0] in "mp" and r[2] and not r[9]:
                groups.setdefault((st, norm(r[2])), []).append(i)
    cleared = 0
    for (st, site), ids in groups.items():
        b, h = files[st]["b"], host("https://" + site)
        county = lambda i: slug((b.get("c" + i[1:6]) or ["", ""])[1]) if i[0] == "m" else ""
        drop = []
        if len(ids) > 1 and len({words(b[i][1]) for i in ids}) == 1:
            named = [i for i in ids if county(i) and county(i) in h.replace("-", "")]
            if named:                    # the address names a county: the site belongs to that county's town alone
                drop = [i for i in ids if i not in named]
            elif len({i[1:6] for i in ids if i[0] == "m"}) > 1:
                drop = ids               # same-named towns in different counties and nothing says whose it is
        elif all(i[0] == "m" for i in ids) and "county" in h and not any(words(b[i][1]) in h.replace("-", "") for i in ids):
            drop = ids
        for i in drop:
            r = (b[i] + [""] * 15)[:15]
            r[2] = ""
            if host(r[3]) == h:
                r[3] = r[4] = ""
            r[10] = [m for m in (r[10] or []) if host(m[3] if len(m) > 3 else "") != h] or ""
            if host(r[12]) == h:
                r[12], r[14] = "", ""
            reg.get("s", {}).pop(f"{st}:{i}", None)
            while r and r[-1] in ("", None, []):
                r.pop()
            b[i] = r
            cleared += 1
    for st, d in files.items():
        open(os.path.join(data, "seat", f"{st}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    open(lf, "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{cleared} sites taken back from same-named governments")


if __name__ == "__main__":
    main(sys.argv[1])
