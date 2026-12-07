"""Build transform/seeds/ai_exposure_occupation.csv from Eloundou, Manning, Mishkin and Rock (2023),
"GPTs are GPTs" (github.com/openai/GPTs-are-GPTs, MIT licence), file data/occ_level.csv, pinned to
one commit so the seed can't change under us.

The source scores O*NET-SOC occupations (e.g. 15-1252.00). OEWS uses 6-digit SOC 2018 codes
(15-1252), so detailed O*NET codes are averaged into their SOC code. "beta" = E1 + 0.5*E2: the share
of an occupation's tasks an LLM could speed up by at least half, counting tasks that need extra
software at half weight. human_* are the authors' annotators; gpt4_* is GPT-4's rating.

Run from the repo root: python scripts/make_exposure_seed.py
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import requests

COMMIT = "0471612fef3cc22b74fb884d27bff9dbd3770582"
URL = f"https://raw.githubusercontent.com/openai/GPTs-are-GPTs/{COMMIT}/data/occ_level.csv"
OUT = Path(__file__).resolve().parent.parent / "transform" / "seeds" / "ai_exposure_occupation.csv"


def main() -> None:
    df = pd.read_csv(io.BytesIO(requests.get(URL, timeout=60).content))
    df["soc"] = df["O*NET-SOC Code"].str.slice(0, 7)
    g = df.groupby("soc").agg(
        title=("Title", "first"), onet_codes=("O*NET-SOC Code", "count"),
        exposure_human_beta=("human_rating_beta", "mean"), exposure_gpt4_beta=("dv_rating_beta", "mean"),
        exposure_human_alpha=("human_rating_alpha", "mean"), exposure_human_gamma=("human_rating_gamma", "mean"),
    ).reset_index()
    # the title of the .00 code is the SOC occupation's own title
    base = df[df["O*NET-SOC Code"].str.endswith(".00")].set_index("soc")["Title"]
    g["title"] = g["soc"].map(base).fillna(g["title"])
    for c in [c for c in g.columns if c.startswith("exposure_")]:
        g[c] = g[c].round(4)
    g.to_csv(OUT, index=False)
    print(f"wrote {len(g)} SOC occupations to {OUT}")


if __name__ == "__main__":
    main()
