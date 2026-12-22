"""Take a Seat: whose names are these? (December 22, 2026) Runs after seat_tidy.py, over every roster in a state at once.

A town's page often lists everyone who represents its people, and a reader takes them all for the council. Some counties and towns
also share a page. Each rule takes names off the governments they don't govern. A card with no names links to the government's own page.

  1. The President or Vice President on a local roster means the page was a list of everyone's representatives. The roster goes.
  2. A state legislator listed by the legislative district he holds goes. Two of them, and the roster goes.
  3. County officials on a town's roster go, when at least half the roster is the county's and the titles are a county's.
  4. One roster on several towns of the same name goes to the one whose own site carries it, and off the rest.
  5. One roster on a town and a school district goes to the one its titles fit.
  6. Names read from another government's site go with it.

  python3 seat_whose.py <data dir> [--show]
"""
import collections, glob, json, os, re, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
NATION = {("donald", "trump"), ("jd", "vance"), ("joe", "biden"), ("joseph", "biden"), ("kamala", "harris")}
COUNTYISH = re.compile(r"commissioner|judge|precinct|supervisor|county|director|district", re.I)
SCHOOL = re.compile(r"board|trustee|school|superintendent|director|committee", re.I)
TOWN = re.compile(r"council|mayor|alder|commission|select|village|city|town|ward", re.I)
SHARED = re.compile(r"legistar|granicus|civicplus|primegov|boarddocs|diligent|simbli|sos\.la\.gov|google|facebook|municode|civicweb|civicclerk|iqm2|novusagenda|escribe|"
                    r"apptegy|finalsite|thrillshare|edlio|schoolblocks|\.k12\.", re.I)


def nm(n):
    n = re.sub(r"^J\.?\s?D\.? (?=Vance)", "JD ", n)
    n = re.sub(r"\(.*?\)|\".*?\"|“.*?”", "", n)
    w = [x for x in re.sub(r"[^a-z' -]", " ", n.lower().replace(".", "")).split() if x not in ("jr", "sr", "ii", "iii", "iv", "hon")]
    return (w[0], w[-1]) if len(w) > 1 else None


def host(u):
    return urllib.parse.urlsplit(u if "://" in u else "https://" + u).netloc.lower().removeprefix("www.") if u else ""


def legislators(data, st):
    out = {}
    try:
        d = json.load(open(os.path.join(data, "reps", st + ".json")))
    except Exception:
        return out
    for ch in ("lower", "upper"):
        for dist, L in (d.get(ch) or {}).items():
            for p in L:
                if nm(p[0]):
                    out.setdefault(nm(p[0]), set()).add(re.sub(r"\D", "", str(dist)) or str(dist).lower())
    return out


def main(data, show=False):
    n = collections.Counter()
    hand = json.load(open(os.path.join(data, "seat", "hand_people.json"))) if os.path.exists(os.path.join(data, "seat", "hand_people.json")) else {}
    for f in sorted(glob.glob(os.path.join(data, "seat", "[A-Z][A-Z].json"))):
        st = os.path.basename(f)[:2]; d = json.load(open(f)); B = d["b"]; leg = legislators(data, st); hit = False
        R = {i: r for i, r in B.items() if len(r) > 14 and r[14] and f"{st}:{i}" not in hand}
        key = lambda r: frozenset(filter(None, (nm(p[0]) for p in r[14])))

        def off(i, rows, why):
            nonlocal hit
            r = B[i]; keep = [p for p in r[14] if p not in rows]
            if len(keep) < 2 and not (len(keep) == 1 and re.search(r"mayor|president|executive|supervisor", keep[0][1], re.I)):
                keep = []
            if show:
                print(st, r[0], r[1], "|", why, "| off:", [p[0] for p in r[14] if p not in keep][:6], "| left", len(keep))
            n[why] += 1; hit = True
            r[14] = keep or ""
            if not keep:
                r[12] = r[12] if host(r[12]) and host(r[12]) == host(r[2]) and why == "town and school" else ""
                R.pop(i, None)

        for i, r in list(R.items()):
            if any(nm(p[0]) in NATION for p in r[14]):
                off(i, r[14], "a list of everyone's representatives"); continue
            L = [p for p in r[14] if nm(p[0]) in leg and (m := re.search(r"District\s*(\d+)", p[1])) and m.group(1) in leg[nm(p[0])]]
            if L:
                off(i, r[14] if len(L) > 1 else L, "state legislators"); continue
        for i, r in list(R.items()):
            cs = d["p"].get(i, []) if i[0] == "p" else ["c" + i[1:6]] if i[0] == "m" else []
            for c in cs:
                if c in R:
                    k = key(R[c]); L = [p for p in r[14] if nm(p[0]) in k]
                    if len(L) >= 2 and len(L) * 2 >= len(r[14]) and all(COUNTYISH.search(p[1]) or re.search(r"chair|clerk|secretary", p[1], re.I) for p in L):
                        off(i, L, "the county's officials"); break
        same = collections.defaultdict(list)
        for i, r in R.items():
            k = key(r)
            if len(k) > 1:
                same[k].append(i)
        for k, L in same.items():
            if len(L) < 2:
                continue
            muni = [i for i in L if i[0] in "pm"]; school = [i for i in L if i[0] == "s"]
            if len(muni) > 1 and len({B[i][1] for i in muni}) == 1 and len({i[1:6] for i in muni if i[0] == "m"} | {c[1:] for i in muni if i[0] == "p" for c in d["p"].get(i, [])}) > 1:
                mine = [i for i in muni if B[i][2] and host(B[i][2]) == host(B[i][12] if len(B[i]) > 12 else "")] or [i for i in muni if B[i][2]]
                for i in muni:
                    if len(mine) != 1 or i != mine[0]:
                        off(i, B[i][14], "another town of the same name")
            if len(muni) == 1 and len(school) == 1 and muni[0] in R:
                t = [p[1] for p in B[muni[0]][14]]; s, c = sum(bool(SCHOOL.search(x)) for x in t), sum(bool(TOWN.search(x)) for x in t)
                if c >= s:
                    off(school[0], B[school[0]][14], "town and school")
                if s >= c:
                    off(muni[0], B[muni[0]][14], "town and school")
        own = collections.defaultdict(set)
        for i, r in B.items():
            if len(r) > 2 and r[2]:
                own[host(r[2])].add(i)
        for i, r in list(R.items()):
            h = host(r[12])
            if h and not SHARED.search(h) and h != host(r[2]) and own.get(h) and i not in own[h] and {j[0] for j in own[h]} & ({"s"} if i[0] == "s" else {"p", "m", "c"}):
                off(i, r[14], "another government's site")
        if hit and not show:
            json.dump(d, open(f, "w"), ensure_ascii=False, separators=(",", ":"))
    return "; ".join(f"{k}: {v}" for k, v in n.items()) or "nothing to take off"


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else "data", "--show" in sys.argv))
