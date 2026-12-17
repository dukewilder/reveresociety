"""Refreshes the data behind Have Your Say and Emergencies in Force from the Federal Register, GovInfo, and Congress.gov.
Runs twice a day on GitHub (see .github/workflows/refresh.yml). Standard library only.

Writes, relative to the site root:
  data/comments.json     proposed federal rules open for public comment, closing soonest first
  data/counts.json       laws passed and final rules published since the current Congress began
  data/closed.json       significant proposed rules whose comment period closed in the last year, with any final rule
  data/emergencies.json  updates renewal dates, adds new declarations, drops explicit terminations
  data/emergency_powers.json  refreshes how many Federal Register documents cited each emergency order in the past year
  data/insurance.json    the insurance section of Permission Slips, kept current by insurance_watch.py

Usage: python3 refresh.py [site_root]"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
FR = "https://www.federalregister.gov/api/v1/documents.json"
UA = {"User-Agent": "reveresociety.org data refresh (contact@reveresociety.org)"}
CONGRESS = {"number": 119, "start": "2025-01-03"}
PRESIDENCIES = [("1977-01-20", "Jimmy Carter"), ("1981-01-20", "Ronald Reagan"), ("1989-01-20", "George H. W. Bush"),
                ("1993-01-20", "Bill Clinton"), ("2001-01-20", "George W. Bush"), ("2009-01-20", "Barack Obama"),
                ("2017-01-20", "Donald Trump"), ("2021-01-20", "Joe Biden"), ("2025-01-20", "Donald Trump")]


def get(url, params=None, raw=False):
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                body = r.read().decode("utf-8", "replace")
                return body if raw else json.loads(body)
        except Exception as e:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def fr_all(params):
    """Every result of a Federal Register search, following the pages."""
    out, page = [], 1
    while True:
        res = get(FR, {**params, "per_page": 200, "page": page})
        out += res.get("results", [])
        if page >= res.get("total_pages", 1) or page >= 25:
            return out
        page += 1


def save(name, obj):
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, name)
    # always write, so the "checked" and "updated" dates on the site stay true
    open(path, "w").write(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    print("saved", name)


def docket_of(d):
    """The rule's docket. "d" is the id; "r" is 1 when the docket lives on Regulations.gov."""
    m = re.search(r"regulations\.gov/(?:commenton|comment|document)/([A-Za-z0-9_.-]+)", d.get("comment_url") or "")
    if m:
        return {"d": re.sub(r"-\d{4,}$", "", m.group(1)), "r": 1}
    for x in d.get("docket_ids") or []:
        m = re.search(r"\b([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{4}-\d{3,})\b", x)
        if m:
            return {"d": m.group(1), "r": 0}
    return {}


def closed(days=365):
    """Significant proposed rules whose comment period closed lately, and the final rule if one has come out."""
    today = date.today()
    fields = ["title", "agencies", "comments_close_on", "html_url", "comment_url", "regulations_dot_gov_info", "docket_ids"]
    docs = fr_all({"conditions[type][]": "PRORULE", "conditions[significant]": "1", "fields[]": fields,
                   "conditions[comment_date][gte]": (today - timedelta(days=days)).isoformat(),
                   "conditions[comment_date][lte]": (today - timedelta(days=1)).isoformat()})
    rules = []
    for d in docs:
        if not d.get("comments_close_on"):
            continue
        ags = d.get("agencies") or []
        child = [a for a in ags if a.get("parent_id")]
        agency = (child or ags or [{"name": ""}])[0].get("name") or ""
        info = d.get("regulations_dot_gov_info") or {}
        r = {"t": d["title"].strip(), "a": agency, "c": d["comments_close_on"], "u": d["html_url"],
             "n": info.get("comments_count"), **docket_of(d)}
        if r.get("d"):
            try:
                fin = get(FR, {"conditions[type][]": "RULE", "conditions[docket_id]": r["d"], "order": "oldest", "per_page": 5,
                               "conditions[publication_date][gte]": r["c"], "fields[]": ["publication_date", "html_url"]})
                if fin.get("results"):
                    f = fin["results"][0]
                    r["f"] = {"date": f["publication_date"], "url": f["html_url"]}
            except Exception as e:
                print("final rule lookup failed:", r["d"], e)
        rules.append(r)
    rules.sort(key=lambda r: (r["c"], r["t"]), reverse=True)
    save("closed.json", {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "days": days, "rules": rules})
    return len(rules)


def powers():
    """How many Federal Register documents cited each emergency order in the past year."""
    path = os.path.join(DATA, "emergency_powers.json")
    if not os.path.exists(path):
        return 0
    data = json.load(open(path))
    since = (date.today() - timedelta(days=data.get("since_days", 365))).isoformat()
    for order, p in data["powers"].items():
        try:
            res = get(FR, {"conditions[term]": f'"{p["term"]}"', "conditions[publication_date][gte]": since, "per_page": 1,
                           "fields[]": "document_number"})
            p["cites"] = res.get("count")
        except Exception as e:
            print("cite count failed:", order, e)
        time.sleep(0.3)
    data["checked"] = date.today().isoformat()
    save("emergency_powers.json", data)
    return len(data["powers"])


def comments():
    today = date.today().isoformat()
    fields = ["title", "agencies", "comments_close_on", "html_url", "comment_url", "significant", "abstract",
              "publication_date", "document_number", "regulations_dot_gov_info", "docket_ids"]
    docs = fr_all({"conditions[type][]": "PRORULE", "conditions[comment_date][gte]": today, "fields[]": fields,
                   "order": "oldest"})
    rules = []
    for d in docs:
        if not d.get("comments_close_on") or d["comments_close_on"] < today:
            continue
        ags = d.get("agencies") or []
        child = [a for a in ags if a.get("parent_id")]
        agency = (child or ags or [{"name": ""}])[0].get("name") or (ags[0].get("raw_name", "") if ags else "")
        abstract = re.sub(r"\s+", " ", d.get("abstract") or "").strip()
        if len(abstract) > 320:
            abstract = abstract[:320].rsplit(" ", 1)[0] + "…"
        info = d.get("regulations_dot_gov_info") or {}
        rules.append({"t": d["title"].strip(), "a": agency, "c": d["comments_close_on"], "s": 1 if d.get("significant") else 0,
                      "u": d["html_url"], "k": (d.get("comment_url") or "").replace("http://", "https://"),
                      "x": abstract, "n": info.get("comments_count"), "p": d.get("publication_date"), **docket_of(d)})
    rules.sort(key=lambda r: (r["c"], r["t"]))
    save("comments.json", {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "count": len(rules),
                           "rules": rules})
    return len(rules)


def counts():
    path = os.path.join(DATA, "counts.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    out = dict(old)
    facet = "https://www.federalregister.gov/api/v1/documents/facets/type"
    try:
        allr = get(facet, {"conditions[publication_date][gte]": CONGRESS["start"]})
        sig = get(facet, {"conditions[publication_date][gte]": CONGRESS["start"], "conditions[significant]": "1"})
        out["rules"] = allr.get("RULE", {}).get("count")
        out["significant"] = sig.get("RULE", {}).get("count")
        out["rules_checked"] = date.today().isoformat()
    except Exception as e:
        print("rule count failed:", e)
    laws = None
    try:
        # public laws are numbered in order, so the highest number is the count
        key = os.environ.get("CONGRESS_API_KEY") or "DEMO_KEY"
        res = get(f"https://api.congress.gov/v3/law/{CONGRESS['number']}/pub", {"api_key": key, "format": "json", "limit": 25})
        laws = max((int(l["number"].split("-")[1]) for b in res.get("bills", []) for l in b.get("laws", [])
                    if l.get("type") == "Public Law"), default=None)
    except Exception as e:
        print("Congress.gov law count failed, trying GovInfo:", e)
        try:
            res = get(f"https://www.govinfo.gov/bulkdata/json/PLAW/{CONGRESS['number']}/public")
            laws = sum(1 for f in res.get("files", []) if re.match(r"PLAW-\d+publ\d+\.xml$", f.get("name", "")))
        except Exception as e2:
            print("GovInfo law count failed:", e2)
    if laws and laws >= (old.get("laws") or 0):
        out["laws"] = laws
        out["laws_checked"] = date.today().isoformat()
    out["congress"] = CONGRESS["number"]
    out["since"] = CONGRESS["start"]
    save("counts.json", out)


def president(d):
    return [n for s, n in PRESIDENCIES if d >= s][-1]


def order_key(kind, num):
    return ("E.O. " if kind.lower().startswith("executive") else "Proclamation ") + num


def emergencies(days=None):
    path = os.path.join(DATA, "emergencies.json")
    data = json.load(open(path))
    ledger = {e["order"]: e for e in data["emergencies"]}
    since = (date.today() - timedelta(days=days)).isoformat() if days else \
        (date.fromisoformat(data.get("checked", "2026-11-01")) - timedelta(days=21)).isoformat()
    docs = fr_all({"conditions[type][]": "PRESDOCU", "conditions[term]": '"national emergency"',
                   "conditions[publication_date][gte]": since, "order": "oldest",
                   "fields[]": ["title", "signing_date", "publication_date", "html_url", "executive_order_number",
                                "proclamation_number", "document_number"]})
    latest = data.get("latest", [])
    seen = {x["doc"] for x in latest}
    for d in docs:
        title = re.sub(r"\s+", " ", d.get("title") or "").strip()
        when = d.get("signing_date") or d.get("publication_date")
        try:
            # the Federal Register's own text pages turn scripts away; GovInfo serves the same text
            page = get(f"https://www.govinfo.gov/content/pkg/FR-{d['publication_date']}/html/{d['document_number']}.htm", raw=True)
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page)).replace("&nbsp;", " ")
        except Exception as e:
            print("could not read", d.get("document_number"), e)
            continue
        kind = "other"
        if title.lower().startswith("continuation of the national emergency"):
            m = re.search(r"(?:by|in) (Executive Order|Proclamation) (\d{4,5})", text)
            if m:
                key = order_key(*m.groups())
                kind = "renewed"
                for k in [key] + [a for a, b in data.get("renews_with", {}).items() if b == key]:
                    if k in ledger and (not ledger[k].get("renewed") or ledger[k]["renewed"] < when):
                        ledger[k]["renewed"] = when
        m = re.search(r"terminat\w*\s+the\s+national\s+emergenc\w*\s+(?:declared|with respect to)[^.]{0,200}?"
                      r"(Executive Order|Proclamation)\s+(\d{4,5})", text, re.I)
        if m and kind != "renewed":
            key = order_key(*m.groups())
            if key in ledger:
                gone = ledger.pop(key)
                data.setdefault("ended", []).append({**gone, "ended": when, "ended_by": d["html_url"]})
                kind = "ended"
        num = d.get("executive_order_number") or d.get("proclamation_number")
        if num and kind == "other" and re.search(r"hereby declare a national emergency", text, re.I):
            key = order_key("Executive Order" if d.get("executive_order_number") else "Proclamation", str(num))
            kind = "declared"
            if key not in ledger and not any(e["order"] == key for e in data.get("ended", [])):
                ledger[key] = {"order": key, "declared": when, "president": president(when), "title": title,
                               "renewed": None, "link": d["html_url"]}
        if d["document_number"] not in seen and kind != "other":
            latest.append({"doc": d["document_number"], "kind": kind, "date": when, "title": title, "url": d["html_url"]})
            seen.add(d["document_number"])
    data["emergencies"] = sorted(ledger.values(), key=lambda e: (e["declared"], e["order"]))
    data["latest"] = sorted(latest, key=lambda x: x["date"], reverse=True)[:8]
    data["checked"] = date.today().isoformat()
    save("emergencies.json", data)
    return len(ledger)


if __name__ == "__main__":
    import insurance_watch
    days = int(os.environ["LOOKBACK_DAYS"]) if os.environ.get("LOOKBACK_DAYS") else None
    for name, fn in (("comments", comments), ("closed", closed), ("counts", counts), ("emergencies", lambda: emergencies(days)),
                     ("powers", powers), ("insurance", lambda: insurance_watch.run(DATA))):
        try:
            print(name, fn())
        except Exception as e:
            print(name, "FAILED:", e)
