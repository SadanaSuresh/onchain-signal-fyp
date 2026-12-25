import sys
import pandas as pd

# Usage: python build_address_list.py <okx_reserves_file> <report_date>
src, report_date = sys.argv[1], sys.argv[2]

if src.lower().endswith((".xlsx", ".xls")):
    raw = pd.read_excel(src, header=None, dtype=str)
else:
    raw = pd.read_csv(src, header=None, dtype=str, sep=None, engine="python")

raw = raw.fillna("")
start = raw.index[(raw[0].str.strip() == "coin") & (raw[1].str.strip() == "Type")][0]
df = raw.iloc[start + 1:].copy()
df.columns = [c.strip() for c in raw.iloc[start]]
df = df[df["address"].str.strip() != ""]

keep = df[df["Network"].isin(["BTC", "ETH"])].copy()
keep["chain"] = keep["Network"].map({"BTC": "bitcoin", "ETH": "ethereum"})
keep["address"] = keep["address"].str.strip()
keep.loc[keep["chain"] == "ethereum", "address"] = keep["address"].str.lower()

out = keep[["chain", "address"]].drop_duplicates()
out.insert(0, "exchange", "OKX")
out["source"] = "OKX Proof of Reserves file, Reserves tab"
out["report_date"] = report_date
out["date_collected"] = "2026-12-25"
out.to_csv("exchange_addresses.csv", index=False)
print(out.groupby("chain").size())