"""Temporary probe (deleted before merge): prints shapes and a few rows of public sources."""
import io, re, requests, pandas as pd
UA = {"User-Agent": "labor-market-monitor probe (+https://github.com/bluevvindz/labor-market-monitor)"}
def get(u, **kw):
    try:
        r = requests.get(u, headers=UA, timeout=120, **kw); print(f"\n=== {u} -> {r.status_code} {len(r.content)}B {r.headers.get('content-type')}"); return r
    except Exception as e:
        print(f"\n=== {u} -> ERR {e}"); return None
def post(u, data):
    try:
        r = requests.post(u, data=data, headers=UA, timeout=120); print(f"\n=== POST {u} {data} -> {r.status_code} {len(r.content)}B {r.headers.get('content-type')}"); return r
    except Exception as e:
        print(f"\n=== POST {u} -> ERR {e}"); return None
def csvhead(r, n=4):
    if r is None or r.status_code != 200: return
    try:
        df = pd.read_csv(io.BytesIO(r.content), low_memory=False); print(df.shape); print(df.head(n).to_string()); print(df.tail(n).to_string())
        return df
    except Exception as e: print("parse err", e, r.content[:300])

r = get("https://oui.doleta.gov/unemploy/claims.asp")
if r is not None:
    for m in re.findall(r"<form[^>]*>|<(?:input|select)[^>]*>|<option[^>]*>[^<]{0,30}", r.text)[:80]: print(m)
df = csvhead(get("https://oui.doleta.gov/unemploy/csv/ar539.csv"))
if df is not None: print(df["st"].nunique(), df["rptdate"].min(), df["rptdate"].max())
for u in ["https://oui.doleta.gov/unemploy/wkclaims/report.asp"]:
    for d in [{"level": "nat", "strtdate": "2024", "enddate": "2026", "filetype": "csv"},
              {"level": "nat", "strt_yr": "2024", "end_yr": "2026", "data_type": "csv"}]:
        r = post(u, d)
        if r is not None: print(r.text[:800])

for q in ["2026/2", "2026/1", "2025/4"]:
    r = get(f"https://data.bls.gov/cew/data/api/{q}/industry/10.csv")
    df = csvhead(r, 2)
    if df is not None:
        print(df["agglvl_code"].value_counts().head(12).to_string()); break
csvhead(get("https://data.bls.gov/cew/data/api/2026/1/area/C4266.csv"), 3)

df = csvhead(get("https://www.census.gov/econ/bfs/csv/bfs_monthly.csv"), 3)
if df is not None:
    for c in df.columns[:8]: print(c, df[c].unique()[:12])
get("https://www.census.gov/econ/bfs/csv/date_table.csv")

r = get("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/wage-growth-tracker/wage-growth-data.xlsx")
if r is not None and r.status_code == 200:
    x = pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None)
    for s, d in x.items():
        print("SHEET", s, d.shape); print(d.iloc[:4, :12].to_string())

r = get("https://data.ny.gov/api/catalog/v1?q=WARN&only=datasets&limit=5")
if r is not None and r.ok:
    for res in r.json().get("results", []): print(res["resource"]["id"], res["resource"]["name"], res["resource"].get("data_updated_at"))
for u in ["https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN", "https://www.twc.texas.gov/data-reports/warn-notice",
          "https://esd.wa.gov/about-employees/WARN"]:
    r = get(u)
    if r is not None and r.ok:
        print(sorted(set(re.findall(r'href="([^"]+\.(?:xlsx|xls|csv|pdf)[^"]*)"', r.text, re.I)))[:15])
