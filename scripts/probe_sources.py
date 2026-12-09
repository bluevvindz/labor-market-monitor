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
# ---- A/B national claims
x = requests.post("https://oui.doleta.gov/unemploy/wkclaims/report.asp", headers=UA, timeout=180,
                  data={"level": "us", "final_yr": "2027", "strtdate": "1967", "enddate": "2026", "filetype": "xml", "submit": "Submit"}).content
root = ET.fromstring(x); rows = []
for w in root.iter("week"):
    g = lambda p: num((w.findtext(p) or "").strip())
    rows.append({"week": pd.to_datetime(w.findtext("weekEnded")), "ic_sa": g("InitialClaims/SA"), "ic_nsa": g("InitialClaims/NSA"),
                 "cc_sa": g("ContinuedClaims/SA"), "iur_sa": g("IUR/SA"), "ce": g("CoveredEmployment")})
nat = pd.DataFrame(rows).dropna(subset=["ic_sa"]).set_index("week")
h("national claims latest"); print(nat.tail(6))
nat["ic4"] = nat.ic_sa.rolling(4).mean(); nat["cc4"] = nat.cc_sa.rolling(4).mean()
nat["ce_f"] = nat.ce.ffill()
nat["ic_per_100k_ce"] = nat.ic_sa / nat.ce_f * 1e5
nat["cc_to_ic"] = nat.cc_sa / nat.ic_sa
h("national claims by era (weekly means)"); print(pd.DataFrame({c: era_table(nat[c]) for c in ["ic_sa", "cc_sa", "iur_sa", "ic_per_100k_ce", "cc_to_ic"]}))
last = nat.iloc[-1]; print("latest", nat.index[-1].date(), "ic4", last.ic4, "cc4", last.cc4, "ic/100k", round(nat.ic_per_100k_ce.iloc[-4:].mean(), 1), "cc/ic", round(nat.cc_to_ic.iloc[-4:].mean(), 2), "iur", last.iur_sa)
print("CE non-null count", nat.ce.notna().sum(), "first", nat.ce.first_valid_index())
# percentiles of latest vs 1990+ non-recession weeks
nr = nat.loc["1990":]
print("pct of weeks since 1990 with lower ic_per_100k:", round((nr.ic_per_100k_ce < nat.ic_per_100k_ce.iloc[-4:].mean()).mean() * 100, 1))
print("pct of weeks since 1990 with lower cc/ic:", round((nr.cc_to_ic < nat.cc_to_ic.iloc[-4:].mean()).mean() * 100, 1))
yr = nat.cc_sa.resample("YE").mean().loc["2014":]; print("continued claims SA yearly mean\n", yr.round(0).to_string())
# ---- C state IUR
a = pd.read_csv(io.BytesIO(requests.get("https://oui.doleta.gov/unemploy/csv/ar539.csv", headers=UA, timeout=180).content), low_memory=False)
a["rptdate"] = pd.to_datetime(a.rptdate); a = a[a.rptdate >= "2010-01-01"]
a["iur"] = a.c8 / a.c18 * 100; a["wk"] = a.rptdate.dt.isocalendar().week.astype(int)
h("ar539 check: CA 2026-01-03"); print(a[(a.st == "CA") & (a.rptdate == "2026-01-03")][["c3", "c8", "c18", "c19"]])
latest = a.rptdate.max(); recent = a[a.rptdate > latest - pd.Timedelta(weeks=13)]
base = a[(a.rptdate.dt.year.between(2017, 2019)) & (a.wk.isin(recent.wk.unique()))]
cmp_ = pd.DataFrame({"recent_iur": recent.groupby("st").iur.mean(), "base_iur": base.groupby("st").iur.mean(),
                     "recent_ic_per_ce": recent.groupby("st").apply(lambda d: d.c3.sum() / d.c18.mean() * 1e5 / len(d.rptdate.unique())),
                     "base_ic_per_ce": base.groupby("st").apply(lambda d: d.c3.sum() / d.c18.mean() * 1e5 / len(d.rptdate.unique()))}).dropna()
cmp_["iur_diff"] = cmp_.recent_iur - cmp_.base_iur; cmp_["ic_ratio"] = cmp_.recent_ic_per_ce / cmp_.base_ic_per_ce
h(f"state 13wk to {latest.date()} vs same weeks 2017-19 (n={len(cmp_)})")
print("IUR above base:", (cmp_.iur_diff > 0.05).sum(), "below:", (cmp_.iur_diff < -0.05).sum(), "| initial claims rate above base (>5%):", (cmp_.ic_ratio > 1.05).sum(), "below (<0.95):", (cmp_.ic_ratio < 0.95).sum())
print(cmp_.sort_values("iur_diff").round(2).iloc[list(range(5)) + list(range(-8, 0))])
# ---- D QCEW
q = pd.read_csv(io.BytesIO(requests.get("https://data.bls.gov/cew/data/api/2026/2/industry/10.csv", headers=UA, timeout=180).content), dtype={"area_fips": str})
msa = q[(q.agglvl_code == 40)].copy(); cty = q[q.agglvl_code == 70].copy()
h("QCEW 2026Q2 MSA (own 0)"); print("n", len(msa), "share with job loss yoy (month3):", round((msa.oty_month3_emplvl_pct_chg < 0).mean() * 100, 1))
print("counties n", len(cty), "share with job loss:", round((cty.oty_month3_emplvl_pct_chg < 0).mean() * 100, 1), "disclosure", cty.disclosure_code.value_counts(dropna=False).to_dict())
big = msa[msa.month3_emplvl > 500000].sort_values("oty_month3_emplvl_pct_chg")
print(big[["area_fips", "month3_emplvl", "oty_month3_emplvl_pct_chg", "avg_wkly_wage", "oty_avg_wkly_wage_pct_chg"]].head(12).to_string()); print(big[["area_fips", "month3_emplvl", "oty_month3_emplvl_pct_chg", "oty_avg_wkly_wage_pct_chg"]].tail(8).to_string())
us = q[q.area_fips == "US000"]; print("US total oty", us[["month3_emplvl", "oty_month3_emplvl_pct_chg", "avg_wkly_wage", "oty_avg_wkly_wage_pct_chg"]].to_string())
for t in ["C4194", "C4186", "C4266", "C1242", "C1446", "C3562", "C3108"]:
    r = msa[msa.area_fips == t]; print(t, r[["month3_emplvl", "oty_month3_emplvl_pct_chg", "oty_avg_wkly_wage_pct_chg"]].values.tolist())
# area titles
t = requests.get("https://data.bls.gov/cew/doc/titles/area/area_titles.csv", headers=UA, timeout=60); print("area titles", t.status_code, t.content[:200])
# info sector (1022) and prof & business (1024) by MSA
for ind in ["1022", "1024"]:
    r = requests.get(f"https://data.bls.gov/cew/data/api/2026/2/industry/{ind}.csv", headers=UA, timeout=180)
    d = pd.read_csv(io.BytesIO(r.content), dtype={"area_fips": str}); d = d[(d.agglvl_code == 43) & (d.own_code == 5)]
    print(ind, r.status_code, "MSA rows", len(d), "national-ish disclosed", d.disclosure_code.isna().sum())
# ---- E BFS
b = pd.read_csv(io.BytesIO(requests.get("https://www.census.gov/econ/bfs/csv/bfs_monthly.csv", headers=UA, timeout=180).content))
b = b[(b.sa == "A") & (b.naics_sector == "TOTAL") & (b.geo == "US")]
m = ["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]
long = b.melt(id_vars=["series", "year"], value_vars=m, var_name="mon", value_name="v").dropna()
long["month"] = pd.to_datetime(long.year.astype(str) + "-" + long.mon, format="%Y-%b"); long["v"] = pd.to_numeric(long.v, errors="coerce")
piv = long.pivot_table(index="month", columns="series", values="v").sort_index()
h("BFS SA US by era"); print(pd.DataFrame({c: era_table(piv[c]) for c in ["BA_BA", "BA_HBA", "BA_WBA"] if c in piv}).round(0)); print(piv[["BA_BA", "BA_HBA", "BA_WBA"]].tail(4))
# ---- F Atlanta Fed
w = pd.read_excel(io.BytesIO(requests.get("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/wage-growth-tracker/wage-growth-data.xlsx", headers=UA, timeout=180).content), sheet_name="data_overall", header=1)
w = w.rename(columns={w.columns[0]: "month"}).dropna(subset=["month"]); w["month"] = pd.to_datetime(w.month); w = w.set_index("month")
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
