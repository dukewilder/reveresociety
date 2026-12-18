"""Keeps the state facts on the tool pages current from sources that publish them in the open. Runs every day with
refresh.py on GitHub, standard library only.

Writes, relative to the site root, each file only when every state parsed, so a bad day keeps yesterday's file:
  data/cottage.json      (no longer run; cottage() stays for a page that shows it again) each state's cottage food rules from Forrager's state pages, with the date its editor last
                         updated each one
  data/exchanges.json   each state that runs its own health insurance marketplace, with its website, from CMS's list of
                         State-based Exchanges for the coming plan year; every other state uses HealthCare.gov
  data/recognition.json  each state's universal license recognition rating, from the master data of the Archbridge
                         Institute's latest State Occupational Licensing Index (it finds the newest file on its own)

acp() is kept for when a page shows address programs again; nothing calls it now (Lock It Down went back to the ten steps
alone, December 18, 2026). tools.js lays these over /data/states.json, so the newest reading always wins. The rest of states.json comes from
surveys that sit behind bot walls (NCSL, the Institute for Justice) or from the statutes, and carries its date on the page.

Usage: python3 state_watch.py [site_root]"""
import html, json, os, re, sys, time, urllib.request, zipfile, io, concurrent.futures as cf
from datetime import datetime, timezone

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
UA = {"User-Agent": "Mozilla/5.0 (compatible; reveresociety.org data refresh; contact@reveresociety.org)"}
NAMES = ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware", "District of Columbia",
         "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine",
         "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
         "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
         "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia",
         "Washington", "West Virginia", "Wisconsin", "Wyoming"]
CODES = dict(zip(NAMES, "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()))


def get(url, raw=True):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                body = r.read()
                return body if raw else body.decode("utf-8", "replace")
        except Exception:
            if attempt == 2:
                raise
            time.sleep(4 * (attempt + 1))


def text(h):
    h = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", h))
    return re.sub(r"\n\s*\n*", "\n", re.sub(r"[ \t]+", " ", t))


def save(name, obj):
    os.makedirs(DATA, exist_ok=True)
    open(os.path.join(DATA, name), "w").write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("saved", name)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="minutes")


# ---------------------------------------------------------------- cottage food, from Forrager
def forrager(name):
    t = text(get(f"https://forrager.com/law/{name.lower().replace(' ', '-')}/", raw=False))
    p = [x.strip() for x in t[t.index("At a glance"):t.index("At a glance") + 900].split("\n")]
    after = lambda lbl, n=1: p[p.index(lbl) + 1:p.index(lbl) + 1 + n]
    m = re.search(r"Last updated\s*\n\s*([A-Z][a-z]+ \d+, \d{4})", t)
    r = {"updated": m and m.group(1)}
    if "You can sell up to" in p:
        a, b = after("You can sell up to", 2)
        r["limit"] = f"{a} {b}"
    else:
        r["limit"], r["limit_note"] = None, after("Sales limit", 2)[1]
    perm = after("Permit", 2)
    r["permit"], r["permit_fee"] = perm[0], perm[1] if perm[1].startswith(("About", "Free")) else None
    tr = after("Training", 2)
    r["training"], r["training_fee"] = tr[0], tr[1] if tr[1].startswith("About") else None
    r["inspection"] = after("Kitchen inspection")[0]
    for k, lbl in (("online", "Sell online"), ("ship", "Ship your products"), ("stores", "Sell in stores"), ("perishable", "Sell perishable foods")):
        v = after(lbl, 2)
        r[k] = v[0].lstrip(": ").strip()
        if k == "ship" and r[k] == "Allowed" and v[1] in ("Within the state only", "Including to other states"):
            r["ship_scope"] = v[1]
    return CODES[name], r


def cottage():
    with cf.ThreadPoolExecutor(4) as ex:
        res = dict(ex.map(forrager, NAMES))
    if len(res) < 51:
        raise RuntimeError(f"only {len(res)} states parsed")
    save("cottage.json", {"checked": now(), "states": res})
    return len(res)


# ---------------------------------------------------------------- address confidentiality, from the Missouri Secretary of State
def acp():
    h = get("https://sos.mo.gov/business/SafeAtHome/AddressConfidentialityProgramsByState", raw=False)
    h = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    h = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>', r" [\1] ", h)
    t = text(h)
    lines = t.split("\n")
    idx = {}
    for i, l in enumerate(lines):
        if l.strip() in NAMES and l.strip() not in idx:
            idx[l.strip()] = i
    order = sorted(idx.items(), key=lambda x: x[1])
    out = {}
    for k, (n, i) in enumerate(order):
        j = order[k + 1][1] if k + 1 < len(order) else i + 15
        blk = [x.strip() for x in lines[i + 1:j] if x.strip()]
        urls = [u for u in re.findall(r"\[(https?://[^\]]+)\]", " ".join(blk)) if "email-protection" not in u and "sos.mo.gov" not in u]
        prog = blk[0] if blk else ""
        if "only for driver" in prog.lower():
            out[CODES[n]] = {"prog": "Driver license address confidentiality", "office": blk[1] if len(blk) > 1 else "", "url": None, "dl_only": True}
        elif prog.lower().startswith("no program") or not urls:
            out[CODES[n]] = {"prog": "No program", "office": "", "url": None}
        else:
            out[CODES[n]] = {"prog": prog.lstrip("*"), "office": blk[1] if len(blk) > 1 else "", "url": urls[0].replace("http://", "https://")}
    if len(out) < 51:
        raise RuntimeError(f"only {len(out)} states parsed")

    def resolve(item):
        # follow redirects so the page links straight to where each program lives now
        code, v = item
        if v.get("url"):
            try:
                with urllib.request.urlopen(urllib.request.Request(v["url"], headers=UA), timeout=30) as r:
                    final = r.geturl()
                    if r.status == 200 and final.startswith("https://") and not re.search(r"/(core/)?404|not-?found|/error", final, re.I):
                        v["url"] = final
            except Exception:
                pass
        return code, v
    with cf.ThreadPoolExecutor(6) as ex:
        out = dict(ex.map(resolve, out.items()))
    save("acp.json", {"checked": now(), "states": out})
    return len(out)


# ---------------------------------------------------------------- universal license recognition, from the Archbridge Institute
def cells(z, sheet):
    shared = re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)
    shared = [html.unescape(re.sub(r"<[^>]+>", "", s)) for s in shared]
    rows = []
    for row in re.findall(r"<row[^>]*>(.*?)</row>", z.read(sheet).decode(), re.S):
        vals = {}
        for ref, attrs, body in re.findall(r'<c r="([A-Z]+)\d+"([^>]*)>(.*?)</c>', row, re.S):
            v = re.search(r"<v>(.*?)</v>", body)
            v = v.group(1) if v else re.sub(r"<[^>]+>", "", body)
            vals[ref] = shared[int(v)] if 't="s"' in attrs and v else v
        rows.append(vals)
    return rows


def recognition():
    page = get("https://www.archbridgeinstitute.org/state-occupational-licensing-index/", raw=False)
    links = sorted(set(re.findall(r'href="(https://www\.archbridgeinstitute\.org/wp-content/uploads/[^"]*MasterData[^"]*\.xlsx)"', page)))
    if not links:
        raise RuntimeError("no master data link on the index page")
    z = zipfile.ZipFile(io.BytesIO(get(links[-1])))
    wb = z.read("xl/workbook.xml").decode()
    rid = dict(re.findall(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb))["State Results"]
    rels = z.read("xl/_rels/workbook.xml.rels").decode()
    target = re.search(rf'Id="{rid}"[^>]*Target="([^"]+)"', rels) or re.search(rf'Target="([^"]+)"[^>]*Id="{rid}"', rels)
    rows = cells(z, "xl/" + target.group(1).lstrip("/").replace("xl/", ""))
    head = {v.strip(): k for k, v in rows[0].items()}
    col_state, col_ur = head["State"], head["Universal Recognition"]
    out = {}
    for r in rows[1:]:
        n = (r.get(col_state) or "").strip()
        if n in CODES:
            out[CODES[n]] = (r.get(col_ur) or "No").strip().title()
    if len(out) < 51:
        raise RuntimeError(f"only {len(out)} states parsed")
    year = re.search(r"SOLI[-_ ]?(\d{4})", links[-1])
    save("recognition.json", {"checked": now(), "edition": year and year.group(1), "states": out})
    return len(out)



# ---------------------------------------------------------------- health insurance marketplaces, from CMS
def exchanges():
    h = get("https://www.cms.gov/cciio/resources/fact-sheets-and-faqs/state-marketplaces", raw=False)
    out, year, part, cur = {}, None, None, None
    # the page runs h2 (the kind of exchange and its plan year), then h3 per state, then a list of links
    for m in re.finditer(r"<h([23])[^>]*>(.*?)</h\1>|<a [^>]*href=\"(https?://[^\"]+)\"[^>]*>(.*?)</a>", h, re.S):
        if m.group(1) == "2":
            title = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
            y = re.search(r"Plan Year (\d{4})", title)
            part = None
            if y and title.startswith("State-based Exchanges"):
                part = "own" if "Federal Platform" not in title else "federal"
                year = year or y.group(1)
        elif m.group(1) == "3" and part:
            name = re.sub(r"\s*\(.*?\)", "", html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).replace("\xa0", " ")).strip()
            cur = CODES.get(name)
            if cur and cur not in out:
                out[cur] = {"own": part == "own", "name": None, "url": None}
        elif m.group(3) and part and cur in out and out[cur]["url"] is None:
            text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(4))).replace("\xa0", " ")).strip()
            if not re.search(r"\.pdf$|cms\.gov|hhs\.gov", m.group(3), re.I):
                out[cur]["name"], out[cur]["url"] = re.sub(r"\s*website$", "", text, flags=re.I), m.group(3)
    own = [c for c, v in out.items() if v["own"]]
    if len(own) < 15:
        raise RuntimeError(f"only {len(own)} state exchanges parsed")
    save("exchanges.json", {"checked": now(), "year": year, "states": out})
    return len(out)

if __name__ == "__main__":
    for name, fn in (("recognition", recognition), ("exchanges", exchanges)):
        try:
            print(name, fn())
        except Exception as e:
            print(name, "FAILED:", e)
