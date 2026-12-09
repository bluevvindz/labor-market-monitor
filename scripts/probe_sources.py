"""Temporary probe (deleted before merge), round 3: what do the new sources say, by era?"""
import io, re, requests, pandas as pd, numpy as np, xml.etree.ElementTree as ET
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
UA = {"User-Agent": "labor-market-monitor probe (+https://github.com/bluevvindz/labor-market-monitor)"}
ERAS = pd.read_csv("transform/seeds/eras.csv", parse_dates=["start_month", "end_month"])
ERAS = ERAS[ERAS.start_month >= "1990-01-01"]
def era_table(s, how="mean"):
    out = {}
    for _, e in ERAS.iterrows():
        end = (e.end_month + pd.offsets.MonthEnd(0)) if pd.notna(e.end_month) else s.index.max()
        v = s[(s.index >= e.start_month) & (s.index <= end)]
        if len(v): out[e.label] = round(v.agg(how), 3)
    return pd.Series(out)
def h(t): print(f"\n######## {t}")
num = lambda x: pd.to_numeric(str(x).replace(",", "").replace("\xa0", ""), errors="coerce")

x = requests.post("https://oui.doleta.gov/unemploy/wkclaims/report.asp", headers=UA, timeout=180,
                  data={"level": "us", "final_yr": "2027", "strtdate": "2026", "enddate": "2026", "filetype": "xml", "submit": "Submit"}).content
root = ET.fromstring(x)
for w in list(root.iter("week"))[40:50]: print(w.findtext("weekEnded"), w.findtext("InitialClaims/NSA"), w.findtext("InitialClaims/SA"), w.findtext("ContinuedClaims/SA"))
q = pd.read_csv(io.BytesIO(requests.get("https://data.bls.gov/cew/data/api/2026/2/industry/1022.csv", headers=UA, timeout=180).content), dtype={"area_fips": str})
print(q.groupby(["agglvl_code", "own_code"]).size().to_string()); print("undisclosed", q.disclosure_code.value_counts(dropna=False).to_dict())
q = pd.read_csv(io.BytesIO(requests.get("https://data.bls.gov/cew/data/api/2026/2/industry/51.csv", headers=UA, timeout=180).content), dtype={"area_fips": str})
print(q.groupby(["agglvl_code", "own_code"]).size().to_string())
t = pd.read_csv(io.BytesIO(requests.get("https://data.bls.gov/cew/doc/titles/area/area_titles.csv", headers=UA, timeout=60).content), dtype=str).set_index("area_fips").area_title
for c in ["C4790","C3282","C3890","C4198","C1258","C1446","C3310","C2726","C4170","C1974","C4530","C2554","C1814","C4186","C1674","C1242","C4194","C2342","C2982","C3958"]: print(c, t.get(c))
# ---- F Atlanta Fed
w = pd.read_excel(io.BytesIO(requests.get("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/wage-growth-tracker/wage-growth-data.xlsx", headers=UA, timeout=180).content), sheet_name="data_overall", header=1)
w = w.rename(columns={w.columns[0]: "month"}); w["month"] = pd.to_datetime(w.month, errors="coerce"); w = w.dropna(subset=["month"]).set_index("month").apply(pd.to_numeric, errors="coerce")
w["premium"] = w["Job Switcher"] - w["Job Stayer"]
h("Atlanta Fed WGT (3mma) by era"); print(pd.DataFrame({c: era_table(w[c]) for c in ["Overall", "Job Stayer", "Job Switcher", "premium"]})); print(w[["Overall", "Job Stayer", "Job Switcher", "premium"]].tail(4))
print("months since 1997 with premium <= latest:", round((w.premium <= w.premium.iloc[-1]).mean() * 100, 1))
q4 = pd.read_excel(io.BytesIO(requests.get("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/wage-growth-tracker/wage-growth-data.xlsx", headers=UA, timeout=180).content), sheet_name="Average Wage Quartile", header=None)
print(q4.iloc[1:4].to_string()); print(q4.tail(2).to_string())
# ---- G BLS extras
ids = ["LNS13327709", "LNS12032194", "LNS13025703", "LNS11300060", "CES0500000013", "LNS12300060", "LNS14000000"]
J = requests.post("https://api.bls.gov/publicAPI/v2/timeseries/data/", json={"seriesid": ids, "startyear": "2017", "endyear": "2026"}, headers=UA, timeout=120).json()
print(J.get("status"), J.get("message"))
ser = {}
for s in J["Results"]["series"]:
    ser[s["seriesID"]] = pd.Series({pd.Timestamp(int(d["year"]), int(d["period"][1:]), 1): float(d["value"]) for d in s["data"] if d["period"] != "M13" and d["value"] not in ("-",)}).sort_index()
df = pd.DataFrame(ser); df["real_ahe_yoy"] = df.CES0500000013.pct_change(12, fill_method=None) * 100
h("BLS extras by era (2017+)"); print(pd.DataFrame({c: era_table(df[c]) for c in df.columns}).round(2)); print(df.tail(3).round(2))
