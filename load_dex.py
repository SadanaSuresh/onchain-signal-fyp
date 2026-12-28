import sqlite3
import pandas as pd

hours = pd.date_range("2026-09-01", "2026-11-30 23:00", freq="h", tz="UTC")
con = sqlite3.connect("fyp.db")

df = pd.read_csv("dex_liquidity.csv")
df["hour"] = pd.to_datetime(df["hour"].str.replace(" UTC", ""), utc=True)

for coin in ["btc", "eth"]:
    g = df[df["coin"] == coin].drop(columns="coin").set_index("hour").astype(float)
    missing = len(hours) - len(g)
    g = g.reindex(hours, fill_value=0.0)
    g["net_liquidity"] = g["liquidity_added"] - g["liquidity_removed"]
    g.index.name = "hour"
    g.reset_index().to_sql(f"{coin}_dex_liquidity", con, if_exists="replace", index=False)
    print(coin, len(g), "hours stored,", missing, "hours with no pool activity filled with 0")

con.close()