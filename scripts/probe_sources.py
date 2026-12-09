"""Temporary probe (deleted before merge), round 2."""
import io, re, json, requests, pandas as pd
UA = {"User-Agent": "labor-market-monitor probe (+https://github.com/bluevvindz/labor-market-monitor)"}
def show(tag, r): print(f"\n=== {tag} -> {getattr(r,'status_code',r)} {len(getattr(r,'content',b''))}B {getattr(r,'headers',{}).get('content-type') if r is not None else ''}")
def get(u, **kw):
    try: r = requests.get(u, headers=UA, timeout=120, **kw)
    except Exception as e: r = None; print(e)
    show(u, r); return r
# DOL national SA weekly claims
for ft in ["xml", "xls"]:
    try:
        r = requests.post("https://oui.doleta.gov/unemploy/wkclaims/report.asp", headers=UA, timeout=120,
                          data={"level": "us", "final_yr": "2027", "strtdate": "1967", "enddate": "2026", "filetype": ft, "submit": "Submit"})
        show("POST nat " + ft, r); print(r.text[:1500]); print("...TAIL", r.text[-1200:])
    except Exception as e: print(e)
r = requests.post("https://oui.doleta.gov/unemploy/wkclaims/report.asp", headers=UA, timeout=120,
                  data={"level": "state", "final_yr": "2027", "strtdate": "2026", "enddate": "2026", "filetype": "xml", "states[]": ["CA", "TX"], "submit": "Submit"})
show("POST state xml", r); print(r.text[:1200])
# ETA 539 data map
r = get("https://oui.doleta.gov/dmstree/handbooks/402/402_4/4024c6/4024c6.pdf")
if r is not None and r.ok:
    from pypdf import PdfReader
    pr = PdfReader(io.BytesIO(r.content)); txt = "\n".join((p.extract_text() or "") for p in pr.pages)
    i = txt.find("539"); hits = [m.start() for m in re.finditer(r"ETA\s*539", txt)]
    print("hits", hits[:20])
    for h in hits[:3]: print(txt[h:h+3500]); print("-----")
# WARN options
r = get("https://data.ny.gov/resource/8w53-c4f6.json?$order=:id DESC&$limit=3")
if r is not None and r.ok: print(json.dumps(r.json()[:2], indent=1)[:1500])
r = get("https://data.ny.gov/api/views/8w53-c4f6.json")
if r is not None and r.ok: j = r.json(); print(j.get("name"), j.get("rowsUpdatedAt"), [c["fieldName"] for c in j.get("columns", [])])
for u in ["https://edd.ca.gov/siteassets/files/jobs_and_training/warn/warn_report1.xlsx",
          "https://www.twc.texas.gov/sites/default/files/oei/docs/warn-act-listings-2026-twc.xlsx",
          "https://www.dol.gov/agencies/eta/layoffs/warn"]:
    r = get(u)
    if r is not None and r.ok and "html" in r.headers.get("content-type", ""):
        print(sorted(set(re.findall(r'href="([^"]*warn[^"]*)"', r.text, re.I)))[:20])
# BLS series check (public API v2, no key)
ids = ["CUSR0000SA0", "CUUR0000SA0", "LNS13327709", "LNS12032194", "LNS13025703", "LNS11300060", "CES0500000013",
       "CES0500000032", "LNS13008636", "CIU2020000000000I", "CES0500000008"]
r = requests.post("https://api.bls.gov/publicAPI/v2/timeseries/data/", json={"seriesid": ids, "startyear": "2025", "endyear": "2026", "catalog": True}, headers=UA, timeout=120)
j = r.json(); print(j.get("status"), j.get("message"))
for s in j.get("Results", {}).get("series", []):
    d = s.get("data", []); print(s["seriesID"], (s.get("catalog") or {}).get("series_title"), d[0]["year"] + d[0]["period"] + "=" + d[0]["value"] if d else "NO DATA")
